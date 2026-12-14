"""Independent tensor forward and tiled training derivative for CL12."""
from __future__ import annotations
import math
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import torch as t

from program12 import H,W,GRID,OPTIONS,CYCLE,Step,sha,require,enable

D=16384
TABLE=Path(__file__).with_name("cycle.inc")
if not TABLE.exists():TABLE=TABLE.parents[1]/'lifts'/'cycle.inc'
require(sha(TABLE.read_bytes()).hex()==CYCLE,'cycle digest')
LUT=t.tensor([int(q) for q in TABLE.read_bytes().split(b',') if q.strip()],dtype=t.float64)
OMEGA=2*math.pi/(2**20)
TILE=96


def slot(y,discrete):
    """Forward exactly the specified value. Backward use the continuous tangent."""
    return discrete.detach()+(y-y.detach())


def nearest(x):
    val=x.detach()
    return slot(x,val.sign()*(val.abs()+.5).floor())


def harmonic(x):
    pos=((x.detach().long()+512)//1024)%1024
    return slot((x*OMEGA).sin(),LUT[pos]/D)


def quantized(x):
    val=x.clamp(-128,127)
    return slot(val,val.detach().round())


def pairing(axis):
    stride=(1,64,128)[axis]
    a=t.arange(W).view(-1,2,stride).permute(1,0,2).reshape(2,W//2)
    return a[0],a[1]


def eligible(x):
    f=x*GRID
    return (x.abs()<2)&((x!=0)|~x.signbit())&(f==f.round())


@dataclass(frozen=True)
class Schema:
    site:int
    axis:int
    mode:int
    shift:int=2
    layout:int=1

    def pack(self,theta):
        n,m=OPTIONS[self.layout]
        require(theta.shape==(n+5*m,) and bool(t.isfinite(theta).all()),'theta')
        coeffs=quantized(theta.detach()).to(t.int8)
        rows=coeffs[:n].numpy().tobytes()
        factors=coeffs[n:].reshape(m,5)
        for j,on in enumerate(enable(self.mode)):
            if not on:factors[:,j]=0
        return Step(self.site,self.axis,self.mode,self.shift,self.layout,rows,
                    factors.numpy().tobytes()).validate()

    def read(self,w):
        z=w.T if self.site&32 else w
        require(z.ndim==2 and z.shape[1]==W and 0<z.shape[0]<=H and z.dtype==t.float32,'projection')
        return z

    def params(self,theta,start,end,discrete):
        n,m=OPTIONS[self.layout]
        raw=theta.double()
        co=quantized(raw) if discrete else raw
        u=co[:n].repeat_interleave(H//n)[start:end,None]*(1<<self.shift)
        v=co[n:].reshape(m,5).repeat_interleave(W//(2*m),dim=0)
        return u,v.unbind(dim=1)

    def tile(self,source,theta,ix,start,discrete=True):
        low,high=ix
        u,(angle,one,two,r,s)=self.params(theta,start,start+len(source),discrete)
        origx=source.index_select(1,low)
        origy=source.index_select(1,high)
        cover=eligible(origx)&eligible(origy)
        x=t.where(cover,origx,0.).double()*GRID
        y=t.where(cover,origy,0.).double()*GRID
        rn=nearest if discrete else lambda a:a
        if self.mode in (1,3,4):
            a=angle*(16/D)
            if self.mode==4:
                b=one*(16/D)
                c=two*(16/D)
            else:
                b=rn((2*D)*a/(1+a.square()))/D
                c=a
            x=x-rn(a*y)
            y=y+rn(b*x)
            x=x-rn(c*y)
        if self.mode in (2,3):
            signal=harmonic if discrete else lambda z:(z*OMEGA).sin()
            x=x+rn(signal(y)*one*256)
            y=y+rn(signal(x)*two*256)
        x=x+u*r
        y=y+u*s
        if discrete:
            x=x.float()
            y=y.float()
        x=t.where(cover,(x+0.)/GRID,origx)
        y=t.where(cover,(y+0.)/GRID,origy)
        return x,y,cover

    @t.no_grad()
    def check(self,w,theta,deployed):
        """For generated checks only. A test array may be kept here."""
        z=self.read(w)
        target=self.read(deployed)
        lo,hi=pairing(self.axis)
        skipped=0
        for i in range(0,len(z),TILE):
            a,b,q=self.tile(z[i:i+TILE],theta,(lo,hi),i)
            skipped+=int((~q).sum())
            for p,index in [(a,lo),(b,hi)]:
                want=target[i:i+TILE].index_select(1,index)
                require(t.equal(p.view(t.int32),want.view(t.int32)),'image')
        return skipped

    def pull(self,w,g,theta,discrete=True):
        """No weight clone. Run only after exact inverse. g is the dense model adjoint."""
        z=self.read(w.detach())
        v=self.read(g.detach())
        lo,hi=pairing(self.axis)
        require(z.shape==v.shape,'cotangent')
        param=theta.detach().double().requires_grad_()
        terms=[]
        masked=0
        for i in range(0,len(z),TILE):
            with t.enable_grad():
                x,y,ok=self.tile(z[i:i+TILE],param,(lo,hi),i,discrete)
                u=v[i:i+TILE]
                local=((x.double()*u.index_select(1,lo)).sum()+
                       (y.double()*u.index_select(1,hi)).sum())
                terms.append(float(local.detach()))
                masked+=int((~ok).sum())
                local.backward()
            del x,y,u,ok,local
        d=param.grad
        require(bool(t.isfinite(d).all()),'adjoint')
        return math.fsum(terms),d,masked

    def seeded(self,seed):
        """A deterministic trainable row direction and a zero change."""
        n,m=OPTIONS[self.layout]
        g=t.Generator().manual_seed(seed)
        x=t.zeros(n+m*5,dtype=t.float64)
        x[:n]=t.randn((n,),generator=g,dtype=t.float64).mul_(33).clamp_(-92,92).round_()
        return x
