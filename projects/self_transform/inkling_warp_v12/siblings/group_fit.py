"""Learn within the registered 4092-byte family. Use the live, discrete forward at every update."""
from dataclasses import dataclass
import math
import torch as t
import numpy as np
import derivative as d
import group_ops as op
import backprop as bp
from gqa import paired
from program12 import H,W,enable,require

SITES=op.SITES
INDEX=tuple(tuple(t.tensor(c,dtype=t.long) for c in zip(*paired(bool(axis)))) for axis in (0,1))
BAND=t.from_numpy(op.BUCKET)
N=H+5*op.BANDS


def quantized_rows(v):
    # Straight through on the original continuous row vector. At deployment, each
    # block gets its best common integral magnitude for fixed signs in squared error.
    z=v.detach().reshape(-1,24)
    mag=z.abs().mean(1).round().clamp_(0,127)
    sign=t.where(z<0,-1.,1.)
    hard=(mag[:,None]*sign).flatten()
    return d.slot(v,hard),mag


@dataclass(frozen=True)
class Spec:
    site:int
    axis:int
    mode:int
    shift:int=2

    def pack(self,theta):
        require(theta.shape==(N,) and bool(t.isfinite(theta).all()),'parameters')
        v=theta.detach()
        _,mag=quantized_rows(v[:H])
        signs=np.packbits((v[:H]<0).numpy(),bitorder='little').tobytes()
        row=signs+mag.to(t.uint8).numpy().tobytes()
        coeffs=d.quantized(v[H:]).to(t.int8).reshape(-1,5)
        for j,on in enumerate(enable(self.mode)):
            if not on:coeffs[:,j]=0
        return op.Step(self.site,self.axis,self.mode,self.shift,row,coeffs.numpy().tobytes()).validate()

    def params(self,theta,start,end,discrete):
        v=theta.double()
        rows=v[:H]
        factors=v[H:]
        if discrete:
            rows=quantized_rows(rows)[0]
            factors=d.quantized(factors)
        return (rows[start:end,None]*(1<<self.shift),
                factors.reshape(op.BANDS,5).index_select(0,BAND).unbind(1))

    tile=d.Schema.tile

    def pull(self,w,g,theta,discrete=True):
        require(w.shape==g.shape and w.shape[1]==W and 0<w.size(0)<=H and
            w.dtype==g.dtype==t.float32 and theta.numel()==N,'adjoint geometry')
        ix=INDEX[self.axis]
        param=theta.detach().double().requires_grad_()
        terms=[]
        skipped=0
        for j in range(0,len(w),d.TILE):
            with t.enable_grad():
                x,y,ok=self.tile(w.detach()[j:j+d.TILE],param,ix,j,discrete)
                cot=g.detach()[j:j+d.TILE]
                item=((x.double()*cot.index_select(1,ix[0])).sum()+
                      (y.double()*cot.index_select(1,ix[1])).sum())
                skipped+=int((~ok).sum())
                terms.append(float(item.detach()))
                item.backward()
            del x,y,ok,cot,item
        require(bool(t.isfinite(param.grad).all()),'cotangent')
        return math.fsum(terms),param.grad,skipped

    @t.no_grad()
    def expected(self,w,theta):
        """One-way streaming witness of every output. Keep at most one row tile."""
        import hashlib
        ix=INDEX[self.axis]
        digest=hashlib.sha256()
        excluded=0
        for i in range(0,len(w),d.TILE):
            v=w[i:i+d.TILE].clone()
            x,y,ok=self.tile(v,theta,ix,i)
            v.index_copy_(1,ix[0],x)
            v.index_copy_(1,ix[1],y)
            excluded+=int((~ok).sum())
            digest.update(memoryview(v.numpy()).cast('B'))
            del x,y,v,ok
        return digest.hexdigest(),excluded


class Learner(bp.Lifting):
    def __init__(self,start,axis,mode,rate=1.5,shift=2):
        self.spec={i:Spec(i,axis,mode,shift) for i in SITES}
        self.param={}
        self.rate=rate
        self.start_check={}
        for i,(u,s,v,mag) in start.items():
            col=u[:,0].double()
            vec=t.zeros(N,dtype=t.float64)
            vec[:H]=t.clamp(col/col.square().mean().sqrt()*32,-127,127)
            self.param[i]=vec
        self.opt=None

    def packet(self):
        return op.encode([self.spec[i].pack(self.param[i]) for i in SITES])

    def compare(self,rt):
        import hashlib
        require(not rt.active,'must start from the root')
        before=rt.root
        expected={i:self.spec[i].expected(t.from_numpy(rt.matrices[i]),self.param[i]) for i in SITES}
        with rt.lock:
            entry=rt.move([self.packet()])
            try:
                for k,m in rt.matrices.items():
                    require(expected[k]==(hashlib.sha256(memoryview(m).cast('B')).hexdigest(),
                                        entry['counts'][k][2]),'image')
            finally:leave=rt.move([])
        require(before==leave['states'],'root')
        return dict(expected=expected,entry=entry,leave=leave)
