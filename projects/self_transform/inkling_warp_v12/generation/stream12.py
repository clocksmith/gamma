"""Prefix sharing at prefill, per-request cached decoding for every method."""
from __future__ import annotations
from pathlib import Path
import gc,time,os,hashlib
import torch as t
import measure
import peft_session as ps
from incremental import Cache,wire
from read_cases import need,pin
from corpus import STOP
import backprop as bp
import full_lora
import reader12
from play_language import anchors
import program12 as cl

NOW=time.perf_counter


class Shared(Cache):
    """One execution of each distinct prefix. Copy shared KV to decode lanes explicitly."""
    def __init__(self,tree,seqs,cap):
        super().__init__(len(seqs),max(map(len,seqs))+cap)
        self.tree=tree
        self.paths=[t.where(tree.dist[j]>=0)[0] for j in tree.ends]
        self.length=t.tensor(list(map(len,seqs)))
        for path,seq,j in zip(self.paths,seqs,tree.ends,strict=True):
            need([tree.ids[p] for p in path.tolist()]==seq,'prefill order')
            need(t.equal(tree.dist[j,path],t.arange(len(seq)-1,-1,-1)),'prefill depth')

    def seal(self):
        self.verify()
        self.tree=None
        self.paths=None

    def mix(self,q,k,v,bias,proj,sink):
        if self.tree is None:return super().mix(q,k,v,bias,proj,sink)
        n=len(q)
        slot=self.k
        self.k+=1
        need(k.shape==v.shape==(n,24,128) and slot not in self.kv,'layout')
        buf=k.new_zeros((2,self.n,8,self.limit,128))
        self.kv[slot]=buf
        for i,p in enumerate(self.paths):
            buf[0,i,:,:len(p)]=k[p,::3].transpose(0,1)
            buf[1,i,:,:len(p)]=v[p,::3].transpose(0,1)
        dist=self.tree.dist
        scores=t.einsum('thd,shd->ths',q,k)/128**.5
        scores+=t.einsum('thd,dts->ths',bias,proj[:,dist.clamp(min=0)])
        scores.masked_fill_((dist<0)[:,None,:],-t.inf)
        probs=t.cat([scores,sink.unsqueeze(-1)],2).softmax(2)[:,:,:n]
        return t.einsum('ths,shd->thd',probs,v).reshape(n,-1)

    def conv(self,x,w,dynamic=None):
        if self.tree is None:return super().conv(x,w,dynamic)
        c=self.c
        self.c+=1
        need(c not in self.history,'history')
        buf=x.new_zeros((self.n,3,x.shape[-1]))
        self.history[c]=buf
        for i,p in enumerate(self.paths):buf[i,:min(len(p),3)]=x[p[-3:]].flip(0)
        return self.tree.conv(x,w,dynamic)


class Run:
    """Owner of a CPU model. Restore the plain class before fitting, no extra copy of a site."""
    def __init__(self,m,api,rt):
        self.m=m
        self.api=api
        self.rt=rt
        self.read=m.attention
        self.cls=m.__class__
        self.public=None
        self.normal=full_lora.install(api,ps.install(api))
        self.faster=full_lora.install(api,wire(api))
        self.charge={}

    def attach_public(self,name):
        need(not self.public and not self.rt.active,'wide teacher conflict')
        self.api.guard(40)
        q=next(x for x in reader12.pins() if x['label']==name)
        a,b,c,report=reader12.load(os.environ['LANG_FILES'],q)
        self.public=full_lora.Overlay(os.environ['ROUTED'],a,b,c)
        self.charge=dict(info=report,check=full_lora.inspect(self.public))
        return self.charge

    def release(self):
        need(self.m.attention is self.read and self.m.__class__==self.cls,'dangling session')
        self.public=None
        gc.collect()

    def set(self,overlays,increment):
        m=self.m
        need(m.attention is self.read and m.__class__==self.cls,'busy')
        m.active=[]
        m.__class__=self.faster if increment else self.normal
        m.product=self.public
        if self.public is not None:
            need(not self.rt.active and not overlays,'public double activation')
            m.attention=measure.Products(m,full_lora.SHAPES)
            m.attention.overlay=self.public.attn
            m.attention.gain=1.
        else:
            self.read.overlays=overlays

    def clear(self):
        m=self.m
        if hasattr(m,'history'):del m.history
        m.conv=None
        m.dist=None
        self.read.overlays=[]
        m.attention=self.read
        m.__class__=self.cls
        del m.product

    def forward(self,ids,select=None):
        m=self.m
        self.api.guard(32)
        if self.public is not None:
            m.attention.count.clear()
            self.public.open()
        else:self.read.calls.clear()
        h=m.hidden(ids)
        if hasattr(m,'history'):m.history.verify()
        check=m.attention.verify()
        if self.public is not None:
            need(check['active']==288,'attention count')
            self.public.finish(len(ids))
        if select is not None:h=h[select]
        z=m.logits(h).contiguous()
        need(z.shape==(len(h),200058) and bool(t.isfinite(z).all()),'next logits')
        return z

    @t.no_grad()
    def full(self,seqs,hooks=()):
        from run import Paths
        p=Paths(seqs)
        self.set(hooks,False)
        try:
            self.m.conv=p.conv
            self.m.dist=p.dist
            return self.forward(p.ids,p.ends)
        finally:self.clear()

    def facts(self,frozen,hooks=()):
        start=NOW()
        z=self.full([r[2] for r in frozen],hooks)
        s=ps.summary(z,None)
        # measure.forward pins a list of per-64-row digests. These 16 rows form one block.
        s['raw_sha']=s['sha']
        s['sha']=pin([s['raw_sha']])
        s['seconds']=NOW()-start
        return s

    @t.no_grad()
    def parity(self,frozen,hooks=()):
        start=NOW()
        seqs=[r[2] for r in frozen[:4]]
        direct=[self.full([v[:len(v)-k] for v in seqs],hooks) for k in range(3,-1,-1)]
        self.set(hooks,True)
        checks=[]
        try:
            z,_=self.prefill([v[:-3] for v in seqs],4)
            for j,ref in enumerate(direct):
                if j:z=self.advance(list(range(4)),[v[j-4] for v in seqs])
                checks.append(dict(error=(z-ref).abs().amax(1).tolist(),direct=ref.argmax(1).tolist(),
                                  cached=z.argmax(1).tolist()))
            need(all(p['direct']==p['cached'] and max(p['error'])<=.25 for p in checks),'prefix discrepancy')
        finally:self.clear()
        return dict(checks=checks,seconds=NOW()-start)

    def prefill(self,seqs,lim):
        from run import Paths
        p=Paths(seqs)
        self.m.history=Shared(p,seqs,lim)
        self.m.conv=self.m.history.conv
        self.m.dist=p.dist
        z=self.forward(p.ids,p.ends)
        self.m.history.seal()
        self.m.dist=None
        return z,len(p.ids)

    def advance(self,lanes,ids):
        self.m.history.step(lanes)
        self.m.dist=t.empty((len(lanes),0))
        return self.forward(ids)

    @t.no_grad()
    def generate(self,rows,hooks=(),limit=96):
        keys=sorted(rows,key=lambda x:(len(rows[x]),x))
        seqs=[rows[k] for k in keys]
        self.set(hooks,True)
        try:
            begin=NOW()
            z,n=self.prefill(seqs,limit)
            first=hashlib.sha256(memoryview(z.numpy()).cast('B')).hexdigest()
            histories=[[int(x)] for x in z.argmax(1).tolist()]
            mid=NOW()
            elapsed=[]
            while True:
                lanes=[i for i,row in enumerate(histories) if row[-1]!=STOP and len(row)<limit]
                if not lanes:break
                u=NOW()
                z=self.advance(lanes,[histories[i][-1] for i in lanes])
                for i,word in zip(lanes,z.argmax(1).tolist(),strict=True):histories[i].append(word)
                elapsed.append([len(lanes),NOW()-u])
            end=NOW()
            raw=dict(zip(keys,histories,strict=True))
            size=self.m.history.bytes()
            need(n+sum(q[0] for q in elapsed)==n+sum(map(len,histories))-len(keys),'charge')
            info=dict(keys=keys,inputs=pin(seqs),first_logits=first,prefix=sum(map(len,seqs)),nodes=n,
                      cache_bytes=size,emitted=sum(map(len,histories)),prefill_s=mid-begin,
                      decode_s=end-mid,seconds=end-begin,elapsed=elapsed,output_ids=pin(raw),
                      peak_kib=ps.peak(),cap=limit)
            return raw,info
        finally:self.clear()
