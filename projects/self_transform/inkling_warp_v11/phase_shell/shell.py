"""Rank/unrank a square of native BF16 words by its outer Euclidean shells."""
from functools import lru_cache
from itertools import groupby
from math import isqrt
from hashlib import sha256
from bisect import bisect_left
import numpy as np

TOP=119*128                    # first forbidden positive magnitude, 2^-8
ROOT=147456
WIDTH=2304
ROWS=64
MASK=32768
DC=WIDTH//2
def need(a,label='invalid shell data'):
    if not a:raise ValueError(label)
def digest(a):
    return sha256(a).hexdigest()
def units(w):
    """Magnitude measured in units of one BF16 subnormal."""
    e,m=divmod(int(w),128)
    return w if not e else (128+m)<<(e-1)
def fp(x):
    return (np.asarray(x,dtype='<u4')<<16).view('<f4')
def select(squares,n):
    # Largest integer c such that at least n ordered pairs have squared radius >= c.
    h=len(squares)
    need(0<n<=h*h)
    def enough(c):
        count=0;i=h
        for x in squares:
            while i and squares[i-1]+x>=c:i-=1
            count+=h-i
            if count>=n:return True
        return False
    lo=0;hi=2*squares[-1]+1
    while hi-lo>1:
        m=(hi+lo)//2
        if enough(m):lo=m
        else:hi=m
    return lo

def boundary(size,top):
    sq=[units(j)**2 for j in range(top)]
    c=select(sq,size)
    low=np.array([bisect_left(sq,c-j) for j in sq],'<i8')
    drop=int((top-low).sum())-size
    need(drop>=0)
    # Retain the earliest lexicographic members of the boundary tie.
    for x in range(top-1,-1,-1):
        if drop==0:break
        y=int(low[x])
        if y<top and sq[x]+sq[y]==c:
            low[x]+=1
            drop-=1
    need(not drop)
    pref=np.concatenate(([0],np.cumsum(top-low)))
    need(int(pref[-1])==size)
    return c,pref

def pack(pref,top):
    groups=[]
    j=0
    for k,row in groupby(map(int,np.diff(pref))):
        groups.append((int(pref[j]),j,k))
        j+=len(list(row))
    need(j==top)
    return np.array(groups,dtype=np.dtype([('position','<u4'),('x','<u2'),('n','<u2')]))

def expand(groups,top):
    n=np.empty(top,'<u4')
    before=0;p=0
    need(len(groups)>0 and int(groups[0]['x'])==0)
    for j,r in enumerate(groups):
        i=int(r['x']);k=int(r['n'])
        end=int(groups[j+1]['x']) if j+1<len(groups) else top
        need(i==before and i<end<=top and 0<=k<=top and int(r['position'])==p)
        n[i:end]=k
        p+=(end-i)*k
        before=end
    pref=np.empty(top+1,'<u4')
    pref[0]=0;np.cumsum(n,dtype='<u4',out=pref[1:])
    return pref

def u32_scramble(n):
    """Fixed public positional relabeling, before any data. Applied twice undoes XOR."""
    w=np.arange(n,dtype='<u4')+np.uint32(0x9e3779b9)
    w=(w^(w>>16))*np.uint32(0x7feb352d)
    w=(w^(w>>15))*np.uint32(0x846ca68b)
    return w^(w>>16)

class Orbit:
    def __init__(self,bits=22,top=TOP,cutoff=None):
        need(0<bits<31 and bits%2==0 and 0<top<=TOP)
        self.bits=bits;self.size=1<<bits;self.top=top
        need(self.size<=top*top)
        if cutoff is None:
            c,pref=boundary(self.size,top)
            self.packed=pack(pref,top)
            self.rad2=c
        else:
            c,body=cutoff
            self.packed=np.frombuffer(body,dtype=np.dtype([('position','<u4'),('x','<u2'),('n','<u2')]))
            self.rad2=c
        self.pref=expand(self.packed,top)
        need(int(self.pref[-1])==self.size)
        self.pref.flags.writeable=False;self.packed.flags.writeable=False
    def unrank(self,addr):
        need(addr.dtype==np.uint32 and np.all(addr<self.size))
        x=np.searchsorted(self.pref,addr,side='right')-1
        y=addr+self.top-self.pref[x+1]
        return x.astype('<u2'),y.astype('<u2')
    def rank(self,x,y):
        need(np.all(x<self.top) and np.all(y<self.top))
        end=self.pref[x.astype('<u4')+1]
        need(np.all(self.top-y<=end-self.pref[x]),'not in shell')
        return end-(self.top-y)
    def canonical(self,states,mode):
        need(states.dtype==np.uint32 and np.all(states<self.size))
        if mode=='scalar':
            z=self.bits//2
            x=self.top-1-(states&((1<<z)-1))
            y=self.top-1-(states>>z)
            return x.astype('<u2'),y.astype('<u2')
        need(mode in ('phase','sign'))
        return self.unrank(states)
    def encode(self,states,k,mode='phase'):
        need(k.shape==states.shape and k.dtype==np.uint8 and np.all(k<4))
        x,y=self.canonical(states,mode)
        # Rotation signs for k = 0, 1, 2, 3. Non-phase arms suppress the exchange.
        swap=(mode=='phase') & ((k&1)!=0)
        a=np.where(swap,y,x)^((((k==1)|(k==2)).astype('<u2'))<<15)
        b=np.where(swap,x,y)^((k.astype('<u2')>>1)<<15)
        return np.stack([a,b],axis=-1)
    def decode(self,wire,mode='phase'):
        need(wire.dtype==np.uint16 and wire.shape[-1]==2)
        neg=(wire>>15).astype('u1')
        k=np.array([[0,3],[1,2]],'u1')[neg[...,0],neg[...,1]]
        a,b=wire[...,0]&32767,wire[...,1]&32767
        swap=(mode=='phase') & ((k&1)!=0)
        x=np.where(swap,b,a);y=np.where(swap,a,b)
        if mode=='scalar':
            z=self.bits//2
            for u in (x,y):need(np.all((u>=self.top-(1<<z))&(u<self.top)),'scalar range')
            addr=(self.top-1-x).astype('<u4')+((self.top-1-y).astype('<u4')<<z)
        else:
            need(mode in ('phase','sign'))
            addr=self.rank(x,y)
        return addr,k

@lru_cache(None)
def shell(bits=22):
    return Orbit(bits)
