"""PT01 shared parameters. Convert exact integer fractions to a common Q12 table."""
import hashlib
from functools import lru_cache
import numpy as np
from path_dp import require

MODES=('fixed','diagonal','shared','free','phase','twist','lift')
CANDIDATES=MODES[-3:]
RATES=(1,2,3)
EXTENT=(0,4,20,84)
S=16
UNIT=1<<12
SIZE=dict(fixed=336,diagonal=432,shared=512,free=5376,phase=384,twist=432,lift=432)
def start(b,mode):
    if mode=='shared':return 0
    return EXTENT[b-1]*(16 if mode=='free' else 1)

def key(tag,n):
    return hashlib.shake_256(b'PT01/lists/'+tag.encode()).digest(n)

def shuffle(tag,n):
    z=np.frombuffer(key(tag,4*n),dtype='<u4')
    return np.argsort(z,kind='stable').astype(np.int32)

@lru_cache(None)
def layout(mode,b):
    require(mode in MODES and b in RATES,'layout spec')
    width=1<<(2*b)
    n=width*16
    if mode=='shared':
        off=EXTENT[b-1]*16
        sel=(shuffle('sharing',1344)[off:off+n]%128).reshape(16,width)
    elif mode=='free':sel=np.arange(n).reshape(16,width)+start(b,mode)
    else:sel=np.stack([shuffle(f'{b}/{s}',width) for s in range(16)])+start(b,mode)
    mix=np.frombuffer(key(f'sign/{b}',n),dtype='u1').reshape(16,width)
    return sel,(mix&1)!=0,1-2*((mix>>1)&1).astype('i4'),1-2*((mix>>2)&1).astype('i4')

def div(n,d):
    require(d>0,'denominator')
    return (abs(n)+d//2)//d*(1 if n>=0 else -1)

def apply(mode,x,y,a,b):
    if mode in ('fixed','shared','free'):return x,y
    if mode=='diagonal':return div((192+a)*x,192),div((192+b)*y,192)
    if mode in ('phase','twist'):
        if mode=='phase':p,q=a,64
        else:
            r=x*x+y*y
            u=2*UNIT**2
            p=a*(r+u)+b*(r-u)
            q=64*(r+u)
        c,s,d=q*q-p*p,2*p*q,q*q+p*p
        return div(c*x-s*y,d),div(s*x+c*y,d)
    require(mode=='lift','map')
    u=UNIT**2
    d=32*(u+y*y)
    t=x*d+a*y*u
    q=32*(u*d*d+t*t)
    return div(t,d),div(y*q+b*u*t*d,q)

def split(body,mode):
    require(type(body) is bytes and mode in MODES and len(body)==SIZE[mode],'length')
    n={'free':1344,'shared':128}.get(mode,84)
    centers=np.frombuffer(body,dtype='<i2',count=2*n).reshape(n,2)
    state=np.zeros((3,16,2),dtype='i2')
    if mode=='phase':state[...,0]=np.frombuffer(body,dtype='i1',offset=n*4).reshape(3,16)
    elif mode in ('lift','diagonal','twist'):state[:]=np.frombuffer(body,dtype='i1',offset=n*4).reshape(3,16,2)
    return centers,state

def expand(body,mode,b):
    centers,weights=split(body,mode)
    sel,flip,sx,sy=layout(mode,b)
    out=np.empty((*sel.shape,2),dtype='<i2')
    for s,labels in enumerate(sel):
        a,c=map(int,weights[b-1,s])
        for j,p in enumerate(labels):
            x,y=map(int,centers[p])
            if flip[s,j]:x,y=y,x
            u,v=apply(mode,x*int(sx[s,j]),y*int(sy[s,j]),a,c)
            require(-32768<=u<32768 and -32768<=v<32768,'decoder overflow')
            out[s,j]=u,v
    out.setflags(write=False)
    return out

def load_table(body,mode):
    return {b:expand(body,mode,b).astype('f8')/UNIT for b in RATES}
