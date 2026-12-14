"""Numerical overlays. Apply all fitted terms to each of the 48 active blocks."""
from __future__ import annotations
from collections import Counter
import ctypes as c
import time,os,math,hashlib
from pathlib import Path
import torch as t
from reader12 import require,NHEAD,PAD,R,ATTENTION,EXPERTS,load

SLOTS=('gate_proj','up_proj','down_proj')
MAP=[*range(6),*list(range(6,18))*3,*range(18,24)]
SHAPES={(i,'self_attn.'+v[0]+'.weight'):(v[2],v[1]) for i in range(24) for v in ATTENTION.values()}


def kernel(path):
    f=c.CDLL(str(Path(path).resolve())).add_routed
    f.restype=c.c_int
    f.argtypes=[c.c_void_p]*5+[c.c_int]*4
    return f


def add(f,slot,out,x,ids,factors):
    a,b=factors
    expand=slot<2
    require(ids.ndim==2 and ids.size(1)==8 and 0<len(ids)<=1024 and ids.dtype==t.int64 and ids.is_contiguous(),
            'route data')
    require(out.shape==(ids.numel(),2304) and
            x.shape==((len(ids),2304) if expand else (ids.numel(),1152)),'matrices')
    require(a.ndim==b.ndim==3 and a.shape[1:]==(32,x.size(1)) and
        b.shape[1:]==(1152 if expand else 2304,32) and len(a) in (128,1) and len(b) in (128,1),'rank factors')
    require(all(v.device.type=='cpu' and v.dtype==t.float32 and v.is_contiguous() for v in (out,x,a,b))
            and ids.device.type=='cpu','native memory')
    pointers=[v.data_ptr() for v in (out,x,ids,a,b)]
    require(f(*pointers,len(a),len(b),ids.numel(),slot)==0,'routed multiply')


class Overlay:
    """Tie per-layer LoRA objects across the recurrent schedule."""
    def __init__(self,path,attn,experts,head):
        self.f=kernel(path)
        self.attn=attn
        self.experts=experts
        self.head=head
        self.open()

    def open(self):
        self.visits=[]
        self.count=0
        self.positions=0

    def more(self,out,a,ids,up,i):
        if up:
            self.visits.append(i)
            self.positions+=ids.numel()
        else:require(self.visits[-1]==i,'expert order')
        require(out.dtype==t.float32 and out.is_contiguous(),'base dtype')
        for slot in ((0,1) if up else (2,)):
            add(self.f,slot,out,a,ids,self.experts[i][SLOTS[slot]])
            self.count+=1
        return out

    def finish(self,tokens):
        require(self.visits==MAP and self.count==48*3 and self.positions==tokens*8*48,'expert visits')
        return dict(mlp_calls=self.count,selected_experts=self.positions)

    def output(self,h,w):
        a,b=self.head
        require(h.ndim==2 and w.shape==(NHEAD,2304) and a.shape==(32,2304) and b.shape==(PAD,32),'head')
        code=h@a.T
        return t.cat([30*t.tanh(((h@chunk.float().T)+(code@b[lo:lo+len(chunk)].T))/30)
                      for lo,chunk in zip(range(0,NHEAD,4096),w.split(4096),strict=True)],1)


def install(api,cls):
    # Only the validated local source already used for the pinned packed expert VJP.
    # Retain the existing activation and normalization literally.
    import textwrap
    body=api.src[api.src.index('    def moe('):api.src.index('    def block(')]
    source='return Packed.apply(a,ids,w[pre],w[pre+"_scale"],outer,up,i<20)'
    require(body.count(source)==1 and 'both[:, ::2], both[:, 1::2]' in body,'source')
    body=body.replace(source,'return self.product.more('+source[7:]+',a,ids,up,i)')
    module={}
    exec(compile(textwrap.dedent(body),'wired_routed_product','exec'),vars(api),module)
    fn=module['moe']
    class Complete(cls):
        def moe(self,x,w,i):
            if self.product is None:return super().moe(x,w,i)
            return fn(self,x,w,i)
        def logits(self,h):
            if self.product is None:return super().logits(h)
            return self.product.output(h,self.d['lm_head.weight'])
    return Complete


def rel(x,y):
    u=x.double()
    v=y.double()
    residual=u-v
    ratio=float(residual.norm()/max(float(v.norm()),1e-30))
    require(math.isfinite(ratio) and ratio<.0001,'relative error')
    return dict(relative=ratio,maximum=float(residual.abs().max()),norm=float(v.norm()))


def compare_slot(f,pair,slot,seed):
    gen=t.Generator().manual_seed(seed)
    a,b=pair
    inp=t.randn((128 if slot==2 else 16,a.size(2)),generator=gen)
    ids=t.randperm(128,generator=gen).reshape(16,8)
    tmp=t.zeros((128,2304))
    add(f,slot,tmp,inp,ids,pair)
    if slot<2:
        require(bool((tmp[:,1-slot::2]==0).all()),'neighbor lane')
        tmp=tmp[:,slot::2]
    truth=[]
    for j,e in enumerate(ids.view(-1).tolist()):
        x=inp[j if slot==2 else j//8].double()
        y=a[e%len(a)].double()@x
        truth.append(b[e%len(b)].double()@y)
    return rel(tmp,t.stack(truth))


@t.no_grad()
def inspect(overlay):
    ticks=time.perf_counter()
    checks={}
    for i in (0,11,17,20,23):
        for k,label in enumerate(SLOTS):
            checks[f'{i}/{label}']=compare_slot(overlay.f,overlay.experts[i][label],k,1291+4*i+k)
        for field,cols,rows in ATTENTION.values():
            a,b=overlay.attn[i,'self_attn.'+field+'.weight']
            arg=t.linspace(-.1,.2,cols)[None,:]
            need=(a.shape==(R,cols) and b.shape==(rows,R))
            require(need,'attention layout')
            checks[f'{i}/{field}']=rel((arg@a.T)@b.T,(b.double()@(a.double()@arg.double().T)).T)
    a,b=overlay.head
    v=t.linspace(-.6,.9,2304)[None,:]
    checks['vocabulary']=rel((v@a.T)@b[:NHEAD].T,(b[:NHEAD].double()@(a.double()@v.double().T)).T)
    return dict(checks=checks,maximum=max(v['relative'] for v in checks.values()),seconds=time.perf_counter()-ticks)
