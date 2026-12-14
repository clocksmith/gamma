"""Standard unmerged rank sweep. Mutable variables are only the two trainable factors."""
from __future__ import annotations
import hashlib,math,struct
import numpy as np
import torch as t
from slot_data import need
from call_schedule import RANKS

SITES=(11,17,23)
WIDTH=3072
HEIGHT=2304
HEAD=struct.Struct('<4sBBH8s')
PIN=bytes.fromhex('ddc09c8c476cdecd')
N=96


def rate(r,j):
    need(r in RANKS and j in range(N),'rate')
    base=.0016*(4/r)**.25
    return base*((1+j)/6 if j<6 else .5+.5*math.cos(math.pi*(j-5)/(N-5)))


def pack(factors,r):
    need(sorted(factors)==list(SITES) and r in RANKS,'metadata')
    items=[]
    for k in SITES:
        for v,shape in zip(factors[k],((r,WIDTH),(HEIGHT,r)),strict=True):
            need(tuple(v.shape)==shape and v.dtype==t.float32 and t.isfinite(v).all().item(),'shape')
            items.append(v.detach().numpy().astype('<f4',copy=False).tobytes())
    data=HEAD.pack(b'RA12',1,r,0,PIN)+b''.join(items)
    return data+hashlib.sha256(data).digest()


def unpack(raw):
    need(type(raw)==bytes and len(raw)>=48 and hashlib.sha256(raw[:-32]).digest()==raw[-32:],'digest')
    magic,ver,r,res,model=HEAD.unpack_from(raw)
    need((magic,ver,res,model)==(b'RA12',1,0,PIN) and r in RANKS and
        len(raw)==48+4*3*(WIDTH+HEIGHT)*r,'adapter layout')
    pos=16
    words={}
    for k in SITES:
        pair=[]
        for shape in ((r,WIDTH),(HEIGHT,r)):
            v=np.frombuffer(raw,dtype='<f4',count=math.prod(shape),offset=pos).copy().reshape(shape)
            pos+=v.nbytes
            pair.append(t.from_numpy(v))
        words[k]=tuple(pair)
    need(pos+32==len(raw) and pack(words,r)==raw,'unpack')
    return words


def metrics(values):
    norm=float(values.square().sum())
    p=values.square()/norm
    return dict(captured={r:float(p[:r].sum()) for r in RANKS},
        stable=norm/float(values[0])**2,participation=float(1/p.square().sum()),
        effective=math.exp(float(-(p*p.clamp_min(1e-40).log()).sum())))


def initial(start,r):
    f={}
    for k,(u,s,v,absolute) in start.items():
        a=(s[:r]*(absolute/float(s[:r].norm()))).sqrt()
        f[k]=((a[:,None]*v[:r]).contiguous().requires_grad_(),(-u[:,:r]*a).contiguous().requires_grad_())
    return f


def energy(f):
    res={}
    for k,(a,b) in f.items():
        x=a.detach().double()
        y=b.detach().double()
        _,r=t.linalg.qr(x.T,mode='reduced')
        _,s=t.linalg.qr(y,mode='reduced')
        e=t.linalg.svdvals(s@r.T)
        res[k]=dict(**metrics(e),norm=float(e.norm()),values=e.tolist())
    return res


def tests():
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.manual_seed(334)
    start={k:(t.linalg.qr(t.randn(HEIGHT,32))[0],t.arange(32,0,-1).float(),
              t.linalg.qr(t.randn(WIDTH,32))[0].T,1.) for k in SITES}
    for rank in RANKS:
        f=initial(start,rank)
        raw=pack(f,rank)
        need(len(raw)==48+64512*rank,'file')
        back=unpack(raw)
        need(all(abs(q['norm']-1)<2.e-6 for q in energy(back).values()),'matched start')
        for i in (0,5,7,18,len(raw)//2,len(raw)-1):
            bad=bytearray(raw)
            bad[i]^=16
            try:unpack(bytes(bad))
            except ValueError:pass
            else:raise ValueError('damaged')
        rates=[rate(rank,j) for j in range(N)]
        need(min(rates)>0 and rates.index(max(rates))==5 and len(rates)==N,'schedule')
    return True


if __name__=='__main__':print(tests())
