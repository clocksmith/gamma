"""Systematic positions and basis for the three decoder families.
In calibration only. The production solver must also account for headers."""
from functools import lru_cache
import hashlib,struct
from itertools import combinations,product
import numpy as np

FAMILIES=('graph','two','three')
L=600
R=[1,6,15,28,42,56,70,80,90,100,110,125,142,166,196]
PAY=[L]+[(3**(L-r)).bit_length()-1 for r in R]
PROFILES=((0,1),(1,7),(2,7),(2,5))

def need(b):
    if not b:raise ValueError('phase contract')

class Draw:
    def __init__(self,key):
        self.raw=hashlib.shake_256(('inkling-pc1/'+key).encode()).digest(16384)
        self.i=0
    def draw(self,n):
        need(0<n<=65535)
        while True:
            x=int.from_bytes(self.raw[self.i:self.i+2],'little')
            self.i+=2
            need(self.i<=len(self.raw))
            if x<(65536//n)*n:return x%n
    def permutation(self,n):
        x=list(range(n))
        for j in range(n-1,0,-1):
            i=self.draw(j+1)
            x[i],x[j]=x[j],x[i]
        return x


def endpoints(group,num,den,rows):
    need(group in ('train','check') and (num,den) in PROFILES)
    # 420 is the LCM multiplied by six, ensuring exact rational thresholds.
    total=rows*604
    seed=('inkling-pc1/'+group+'/'+str(num)+'/'+str(den)).encode()
    draws=np.frombuffer(hashlib.shake_256(seed).digest(4*total),'<u2')
    draws=draws[draws<65536//420*420][:total]
    need(len(draws)==total)
    return ((draws%420)<420*num//den).astype('u1').reshape(rows,604)


def systematic(n,count,rng):
    k=min(n,count)
    edges=[(i,) for i in range(n)]
    pool=[]
    while len(edges)<L:
        v=[]
        for i in range(k):
            if not pool:pool=rng.permutation(n)
            legal=next((j for j,x in enumerate(pool) if x not in v),None)
            if legal is None:
                # The only members of the current round are taken. Postpone
                # its end until the next edge and consume a fresh permutation.
                pool.extend(rng.permutation(n))
                legal=next(j for j,x in enumerate(pool) if x not in v)
            v.append(pool.pop(legal))
        edges.append(tuple(v))
    return edges


def edges(family,seed,r):
    need(0<=seed<32 and family in FAMILIES and r in R)
    rng=Draw('%s/%02d/%d'%(family,seed,r))
    if family=='graph':
        out=[]
        for j in range((L+r)//(r+1)):
            perm=rng.permutation(r+1)
            out.extend(zip(perm,perm[1:]+perm[:1]))
        return out[:L]
    return systematic(r,FAMILIES.index(family)+1,rng)


@lru_cache(12)
def menu(family,seed):
    arr=np.full((len(R),L,3),255,'u1')
    for k,r in enumerate(R):
        for j,e in enumerate(edges(family,seed,r)):
            need(len(e)==len(set(e)) and max(e)<r+(family=='graph'))
            arr[k,j,:len(e)]=e
    arr.flags.writeable=False
    return arr


def compress(a):
    return bytes(int(x) for x in a)


def multiplicities(n,invalid):
    # Directions of the two free phases. With b and c held out, the reader
    # recovers the two shifts from coordinates with slopes (1,0), (0,1).
    return tuple(sum(int(x) for x in invalid[j::4]) for j in range(4))


def cover_two(counts):
    """True when every assignment of forbidden phases still has a spare pair."""
    a=sorted(counts,reverse=True)
    if a[0]>=3 or a[-1]>=1:return False
    if a[1]==2 and a[2]>0:return False
    return True


@lru_cache(None)
def intersection(k):
    m=2**k
    s=np.arange(1,m,dtype='u4')
    a=np.array([i.bit_count()&1 for i in range(m)],'u1')
    rows=a[s[:,None]&s[None,:]]
    v=np.bitwise_or.reduce(rows.astype('u4')<<(s-1),axis=1)
    return np.unique(v[:,None]&v[None,:]).astype('u4')
