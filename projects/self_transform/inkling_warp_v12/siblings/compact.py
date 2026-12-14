"""Equal packed-size rank-one alternatives with actual quantization in every forward."""
from __future__ import annotations
import math,hashlib,struct
import numpy as np
import torch as t
import backprop as bp
from program12 import require,HEADER,PIN,sha,W,H

SIZE=4092
N=4096
COUNT=672
SHAPES=((1,W),(H,1))
SEED=b'Self-Transform FW12\0'


def fdscale(x):
    require(x.numel()==1 and t.isfinite(x) and x>=0,'bad scale')
    s=x.clamp_min(2.**-24).half().float()
    require(bool(t.isfinite(s)),'unrepresentable scale')
    return s


def quant4(v):
    x=v.detach().reshape(-1)
    m=x.abs()
    s=m.square().mean().sqrt()/2
    for _ in range(6):
        a=t.where(m>2*s,3.,1.)
        s=t.dot(m,a)/t.dot(a,a)
    s=fdscale(s)
    code=2*(x>=0).int()+(m>2*s).int()
    return s,code.to(t.uint8)


def reveal4(s,c):
    return s*((c.to(t.int32)>>1)*2-1).float()*(1+2*(c&1)).float()


def sign(k,side):
    require(k in bp.SITES and side in (0,1),'mask')
    r=hashlib.shake_256(SEED+bytes([k,side])).digest(N//8)
    return t.from_numpy(np.unpackbits(np.frombuffer(r,'u1'),bitorder='little')).float().mul_(-2).add_(1)


def transform(v):
    require(v.numel()==N and v.dtype==t.float32,'width')
    a=v.reshape(-1)
    n=1
    while n<N:
        p,q=a.reshape(-1,2,n).unbind(1)
        a=t.stack((p+q,p-q),1)
        n*=2
    return a.flatten()*(1/64)


def thin(v,n):
    return t.nn.functional.pad(v.reshape(-1),(0,N-n))


def embed(v,mask):
    return transform(thin(v,v.numel())*mask)[:COUNT].clone()


def regenerate(v,mask,shape):
    require(v.numel()==COUNT,'coefficient count')
    limit=math.prod(shape)
    return (mask[:limit]*transform(thin(v,COUNT))[:limit]).reshape(shape)


def quant8(v):
    p=v.detach().reshape(-1)
    s=fdscale(p.abs().max()/127)
    code=(p/s).round().clamp(-127,127).to(t.int8)
    return s,code


def write_vector(target,seeded):
    if seeded:
        s,c=quant8(target)
        body=c.numpy().tobytes()
    else:
        s,c=quant4(target)
        u=c.view(-1,4)
        body=(u[:,0]|(u[:,1]<<2)|(u[:,2]<<4)|(u[:,3]<<6)).numpy().tobytes()
    return struct.pack('<e',float(s))+body


def unpack(raw):
    require(type(raw)==bytes and len(raw)==SIZE and raw[-32:]==sha(raw[:-32]),'LR packet')
    magic,version,rank,sites,base=HEADER.unpack_from(raw)
    require((version,rank,sites,base)==(1,1,3,PIN[:8]) and magic in (b'Q212',b'FW12'),'family')
    start=HEADER.size
    result={}
    for k in bp.SITES:
        factors=[]
        for side,shape in enumerate(SHAPES):
            s=struct.unpack_from('<e',raw,start)[0]
            require(0<s and math.isfinite(s),'scale')
            start+=2
            if magic==b'Q212':
                n=math.prod(shape)//4
                z=t.from_numpy(np.frombuffer(raw,'u1',count=n,offset=start).copy())
                codes=(z[:,None]>>t.tensor([0,2,4,6],dtype=t.uint8))&3
                x=reveal4(s,codes.flatten()).reshape(shape)
            else:
                n=COUNT
                z=t.from_numpy(np.frombuffer(raw,'i1',count=n,offset=start).copy())
                require(int(z.min())>=-127,'coefficient')
                x=regenerate(z.float()*s,sign(k,side),shape)
            require(x.is_contiguous() and bool(t.isfinite(x).all()),'reconstruction')
            factors.append(x)
            start+=n
        result[k]=tuple(factors)
    require(start+32==len(raw),'length')
    return result


class Compact(bp.LowRank):
    def __init__(self,start,seeded,rate=.002):
        super().__init__(start,1,False,rate)
        self.seeded=seeded
        self.masks={}
        if seeded:
            self.masks={(k,j):sign(k,j) for k in bp.SITES for j in range(2)}
            self.param={k:tuple(embed(v.detach(),self.masks[k,j]).requires_grad_() for j,v in enumerate(pair))
                        for k,pair in self.param.items()}
            self.opt=bp.adam([v for a,b in self.param.values() for v in (a,b)],rate)

    def current(self):
        def values(x,k,j):
            if self.seeded:
                s,c=quant8(x)
                return regenerate((s*c.float())+(x-x.detach()),self.masks[k,j],SHAPES[j])
            s,c=quant4(x)
            return reveal4(s,c).reshape_as(x)+(x-x.detach())
        return {k:tuple(values(v,k,j) for j,v in enumerate(pair)) for k,pair in self.param.items()}

    def packet(self):
        raw=HEADER.pack(b'FW12' if self.seeded else b'Q212',1,1,3,PIN[:8])
        raw+=b''.join(write_vector(x,self.seeded) for k in bp.SITES for x in self.param[k])
        require(len(raw)+32==SIZE,'length')
        return raw+sha(raw)

    @t.no_grad()
    def compare(self):
        wire=self.packet()
        seen=unpack(wire)
        applied=self.current()
        for k in bp.SITES:
            for x,y in zip(applied[k],seen[k],strict=True):
                require(t.equal(x.view(t.int32),y.view(t.int32)),'changed after decoding')
        return dict(sha=sha(wire).hex(),size=len(wire),
                    expanded=sum(x.nbytes for v in seen.values() for x in v),
                    mask_bytes=sum(v.nbytes for v in self.masks.values()))
