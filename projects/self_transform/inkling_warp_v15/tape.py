"""Temporary terminal readouts. Only read states produced by the unchanged base model."""
from contextlib import contextmanager
from hashlib import sha256
import struct

import torch as t

from mask import check,sha
from common import raw

WIDTH=2304
RANK=3
SIZES={'now':1,'last':2,'tape':4}
HEADER=struct.Struct('<4sBBH')


def pack(kind,params):
    reader,writer,gates=params
    size=SIZES[kind]
    check(reader.shape==writer.shape==(RANK,WIDTH) and gates.shape==(RANK,size),'payload')
    bits=HEADER.pack(b'CUT1',size,RANK,WIDTH)
    for x in (reader,writer):
        check(bool(t.isfinite(x).all()),'finite')
        bits+=bytes(raw(x.round().clamp(-127,127).to(t.int8).contiguous()))
    bits+=bytes(raw(gates.float().contiguous()))
    check(len(bits)+32<=16384,'bytes')
    return bits+sha256(bits).digest()


def unpack(kind,packet):
    n=RANK*WIDTH
    check(len(packet)==40+2*n+4*RANK*SIZES[kind],'length')
    words=t.frombuffer(bytearray(packet[8:8+2*n]),dtype=t.int8).float().view(2,RANK,WIDTH)
    gate=t.frombuffer(bytearray(packet[8+2*n:-32]),dtype=t.float32).view(RANK,SIZES[kind])
    q=(*words.unbind(),gate)
    check(pack(kind,q)==packet and bool(t.isfinite(gate).all()),'identity')
    return q


def adjust(history,params):
    """Use fixed-order reductions to make a cached row replayable outside its old batch."""
    h=history[:,0].contiguous()
    if params is None:return h
    u,w,g=params
    x=history[:,:g.size(1)].contiguous()
    rms=(x.square().mean(-1,keepdim=True)+1.e-6).sqrt()
    r=x/rms
    y=h
    for j in range(RANK):
        z=(r*(u[j]/32.)).sum(2)/48.
        a=(z*g[j]).sum(1,keepdim=True)
        y=y+(rms[:,0]*a)*(w[j]/32.)
    return y


def features(h,last,tree):
    check(last.shape==h.shape and h.ndim==2 and h.size(1)==WIDTH,'layers')
    return t.stack([h,last,*[last.index_select(0,idx)*mask for idx,mask in tree.prev[1:3]]],1)


def from_cache(h,cache,indices):
    check(cache.c==192 and cache.k==48,'history')
    x=cache.history[191][indices]
    check(x.shape==(len(h),3,WIDTH),'final convolution')
    return t.cat([h[:,None],x],1)


@contextmanager
def terminal(run,action):
    """Intercept the output after every cache write. Never modify a cached tensor."""
    s=run.serve
    check(s.public is None and s.m.__class__==s.cls,'occupied')
    before=s.normal,s.faster
    def overlay(parent):
        class Terminal(parent):
            def moe(self,x,w,i):
                out=super().moe(x,w,i)
                if i==23:
                    check(not hasattr(self,'last_experts'),'double final')
                    self.last_experts=out
                return out

            def hidden(self,ids,*a,**kw):
                try:
                    h=super().hidden(ids,*a,**kw)
                    last=self.last_experts
                    cache=getattr(self,'history',None)
                    if cache is None:
                        f=features(h,last,self.conv.__self__)
                    elif cache.tree is not None:
                        f=features(h,last,cache.tree)
                        check(t.equal(f[cache.tree.ends],from_cache(h[cache.tree.ends],cache,cache.rows)),'prefill')
                    else:
                        f=from_cache(h,cache,cache.live)
                        check(t.equal(last,f[:,1]),'mixed experts')
                    return action(f)
                finally:
                    if hasattr(self,'last_experts'):del self.last_experts
        return Terminal
    try:
        s.normal,s.faster=map(overlay,before)
        yield
    finally:
        s.normal,s.faster=before


def precompute(run,batch):
    import target_loss as cost
    s=run.serve
    tree,y,n=cost.trace(batch)
    saved=[]
    def capture(f):
        saved.append(f[tree.ends])
        return f[:,0].contiguous()
    with terminal(run,capture):
        s.set([],False)
        try:
            s.m.dist,s.m.conv=tree.dist,tree.conv
            # Mirror stream12.forward when bypassing its vocabulary projection.
            s.read.calls.clear()
            h=s.m.hidden(tree.ids)[tree.ends]
            s.read.verify()
            check(len(saved)==1 and t.equal(h,saved[0][:,0]) and len(h)==n,'forced trace')
        finally:
            s.clear()
    return saved[0],y


def cache_digest(cache):
    out=sha256()
    for name,d in (('kv',cache.kv),('conv',cache.history)):
        for key,z in sorted(d.items()):
            out.update(str((name,key,z.shape,z.dtype)).encode())
            out.update(raw(z.contiguous()))
    for z in (cache.length,cache.grid,cache.rows):
        out.update(raw(z))
    out.update(str((cache.k,cache.c)).encode())
    return out.hexdigest()


def counterfactual(run,seqs,options):
    """Run each program separately, then reconstruct each column from base and one h per lane."""
    s=run.serve
    for index,(name,active) in enumerate(options.items()):
        saved=[]
        def read(f):
            # Keep only the unmodified final h at each live frontier.
            cache=s.m.history
            ids=cache.tree.ends if cache.tree is not None else list(range(len(f)))
            saved.append(f[ids,0].clone())
            return adjust(f,active)
        records=[]
        with terminal(run,read):
            s.set([],True)
            try:
                z,n=s.prefill(seqs,2)
                lanes=list(range(len(seqs)))
                if not index:
                    follow=z.argmax(1).tolist()
                for k in range(2):
                    if k:z=s.advance(lanes,follow)
                    cache=s.m.history
                    h,=saved
                    saved.clear()
                    panel=from_cache(h,cache,lanes)
                    root=cache_digest(cache)
                    compare={}
                    for alt,p in options.items():
                        logits=s.m.logits(adjust(panel,p).contiguous())
                        compare[alt]=sha(raw(logits))
                    check(sha(raw(z))==compare[name] and root==cache_digest(cache),'rebind')
                    records.append(dict(heads=compare,state=root,hidden=sha(raw(h)),
                                        bytes=cache.bytes(),extra=h.nbytes))
            finally:
                s.clear()
        if not index:
            reference=records
        check(records==reference,'cross-path identity')
    return reference
