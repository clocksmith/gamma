"""Fold compact tied parameters through the original differentiable operator."""
from __future__ import annotations
from dataclasses import dataclass
import math,hashlib
import torch as t
import backprop as bp
import program12 as cl
import group_fit as gs
import derivative as d
from micro_pair import PAIRS,SITES,Short,pack,require

@dataclass(frozen=True)
class Schema:
    site:int
    gqa:bool
    axis:int
    mode:int
    n:int
    shift:int=2

    def ix(self):
        return gs.INDEX[self.axis] if self.gqa else d.pairing(self.axis)

    def pack(self,theta):
        require(theta.shape==(144,) and bool(t.isfinite(theta).all()),'parameters')
        if not self.gqa:
            return d.Schema(self.site,self.axis,self.mode,self.shift,0).pack(theta)
        z=d.quantized(theta.detach().clamp(-127,127)).to(t.int8)
        u,v=z[:self.n],z[self.n:].reshape(self.n,-1)
        if self.n==24:
            for j,e in enumerate(cl.enable(self.mode)):
                if not e:v[:,j]=0
        return Short(self.site,self.axis,self.mode,self.n,u.numpy().tobytes(),v.numpy().tobytes()).check()

    def params(self,theta,start,end,discrete):
        raw=theta.double()
        v=d.quantized(raw.clamp(-127,127)) if discrete else raw
        u=v[:self.n].repeat_interleave(cl.H//self.n)[start:end,None]*4
        cols=v[self.n:].reshape(self.n,-1)
        if self.n==48:cols=t.nn.functional.pad(cols,(3,0))
        if self.gqa:
            band=t.arange(8)[:,None]*(self.n//8)+(t.arange(128)*(self.n//8))//128
            table=cols.index_select(0,band.flatten())
        else:table=cols.repeat_interleave(64,dim=0)
        return u,table.unbind(1)

    tile=d.Schema.tile

    def pull(self,w,cot,theta,discrete=True):
        require(w.shape==cot.shape and w.shape[1]==cl.W and 0<len(w)<=cl.H,'width')
        ix=self.ix()
        v=theta.detach().double().requires_grad_()
        masked=0
        acc=[]
        for j in range(0,len(w),d.TILE):
            with t.enable_grad():
                x,y,ok=self.tile(w.detach()[j:j+d.TILE],v,ix,j,discrete)
                g=cot.detach()[j:j+d.TILE]
                z=(x.double()*g[:,ix[0]]).sum()+(y.double()*g[:,ix[1]]).sum()
                z.backward()
                acc.append(float(z.detach()))
                masked+=int((~ok).sum())
            del x,y,ok,z,g
        require(bool(t.isfinite(v.grad).all()),'nonfinite derivative')
        return math.fsum(acc),v.grad,masked

    @t.no_grad()
    def expected(self,w,theta):
        ix=self.ix()
        digest=hashlib.sha256()
        skip=0
        for j in range(0,len(w),d.TILE):
            block=w[j:j+d.TILE].clone()
            x,y,ok=self.tile(block,theta,ix,j)
            block[:,ix[0]]=x
            block[:,ix[1]]=y
            digest.update(memoryview(block.numpy()).cast('B'))
            skip+=int((~ok).sum())
            del block,x,y,ok
        return digest.hexdigest(),skip


class Fit(bp.Lifting):
    def __init__(self,start,tag,rate=1.5):
        self.spec={k:Schema(k,*PAIRS[tag]) for k in SITES}
        self.param={}
        self.rate=rate
        self.start_check={}
        for k,(u,s,v,mag) in start.items():
            n=self.spec[k].n
            u0=u[:,0].double().reshape(n,-1).mean(1)
            x=t.zeros(144,dtype=t.double)
            x[:n]=(32*u0/u0.square().mean().sqrt()).clamp(-127,127)
            self.param[k]=x
        self.opt=None

    def packet(self):
        enc=pack if self.spec[11].gqa else cl.encode
        return enc([self.spec[k].pack(self.param[k]) for k in SITES])

    compare=gs.Learner.compare
