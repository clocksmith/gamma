"""A byte per (rank component, head). All maps include a no-op and a unit gain."""
from functools import lru_cache
import numpy as np

REAL=('diagonal','permute','hadamard')
PAIRED=('phase','twist','sine')
HEAD=REAL+PAIRED
MODES=('four8','byte4','geometric','response',*HEAD)
PRIOR=(11,17,23)
FRESH=(5,12,15,21)
SITES=PRIOR+FRESH
RAW={
    11:'49c834a51d2c5e8a8e2684a468a84065663fe9ce6be047e98fdbafea40dcaf1d',
    17:'256633410371e4b5f0ad6ab901ddeb78b64a7caaa30c1b621d2b6b8070c96ae3',
    23:'3f4e5de3083c8602205cd63e7dea7e8d18ea38bf02db42fb90ad230357da2ad6',
    5:'63ee416934bfb09da04ffa7ebafed5cfee744e7a7cdd4023fafd2a971731a091',
    12:'6434371abfbc7a2e101d229bfab1c08b943aa8b04b5b93e733002588c43a30af',
    15:'784c33a96c7d029ad0694dd19e25fa2a34695638a815e21d2c2f8eb5e83a4325',
    21:'639d761035018b0b8945ee90c5ba9cc3b2c78a59e7cf8523d3bd496d8d7c4555'
}
# 0 is the exact identity. Lower four bits address a shape, upper four an amplitude.
INDEX=np.arange(16,dtype=int)
J=((INDEX+8)%16-8).astype(float)
GAIN=1+J/32

def had(x):
    """Orthonormal, symmetric Walsh-Hadamard action, natural column order."""
    y=x.copy()
    r=1
    while r<128:
        t=y.reshape(-1,2,r)
        a,b=t[:,0].copy(),t[:,1].copy()
        t[:,0]=a+b
        t[:,1]=a-b
        r*=2
    return y/np.sqrt(128.)

@lru_cache(None)
def mappings():
    # Shared tables, independent of adapter, trajectory, labels or fitted codes.
    rng=np.random.Generator(np.random.PCG64(6111723))
    p=np.array([rng.permutation(128) for i in INDEX],dtype='u1')
    p[0]=np.arange(128)
    s=rng.choice([-1,1],(16,128)).astype('i1')
    s[0]=1
    return p,p.argsort(1).astype('u1'),s

def transform(mode,y,k,inverse=False):
    """Independent rows of 128 *normalized* right coefficients, one instruction per row."""
    x=np.asarray(y,dtype=float).reshape(-1,128)
    k=np.broadcast_to(np.asarray(k,dtype=int).ravel(),(len(x),))
    if mode=='response':return x.copy()
    if mode in ('permute','hadamard'):
        p,inv,sign=mappings()
        if inverse:
            z=x if mode=='permute' else np.where(k[:,None]>0,had(x),x)
            return np.take_along_axis(z*sign[k],inv[k],axis=1)
        z=np.take_along_axis(x,p[k],axis=1)*sign[k]
        return z if mode=='permute' else np.where(k[:,None]>0,had(z),z)
    a,b=x[:,0::2],x[:,1::2]
    j=J[k,None]
    if mode=='diagonal':
        g=1.+j/32.
        h=1.-j/32.
        u,v=(a/g,b/h) if inverse else (a*g,b*h)
    elif mode in ('phase','twist'):
        # atan form avoids normalizing a direction at the origin. Squared radius is invariant.
        tau=j/20.
        if mode=='twist':
            r=a*a+b*b
            tau=tau*(1.+.75*(r-2.)/(2.+r))
        c=(1.-tau*tau)/(1.+tau*tau)
        s=2.*tau/(1.+tau*tau)
        if inverse:s=-s
        u,v=c*a-s*b,s*a+c*b
    elif mode=='sine':
        gain=j/16.
        if inverse:
            v=b+gain*np.sin(a)
            u=a-gain*np.sin(v)
        else:
            u=a+gain*np.sin(b)
            v=b-gain*np.sin(u)
    else:raise ValueError('unknown map')
    return np.stack((u,v),axis=2).reshape(-1,128)

def heads(mode,word,parts):
    x=transform(mode,word,parts&15)
    return (x*GAIN[parts>>4,None]).ravel()
