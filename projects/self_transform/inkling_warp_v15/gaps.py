"""Finite-state bias reachability with protected order. Integer bounds and witnesses."""
from hashlib import sha256
import itertools
import numpy as np

# Input scores in [0,1], bias and allowed additions bounded by 2.
# Two FP32 additions per expert at magnitude <=5. One pair costs <=2^-20.
EPS=2.**-19
STEP=2.**-11


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def choices(scores,b,k=8):
    return np.argsort(-(scores+b),axis=1,kind='stable')[:,:k]


def hist(x,b,y):
    # Report margins in the arithmetic of the sorter.
    r=x+b
    rank=np.argsort(-r,axis=1,kind='stable')
    need(np.array_equal(rank[:,:8],y),'native order')
    sorted_scores=np.take_along_axis(r,rank[:,:9],1).astype(float)
    gap=-np.diff(sorted_scores,axis=1)
    return dict(boundary=np.histogram(gap[:,-1],BINS)[0].tolist(),
                order=np.histogram(gap.min(1),BINS)[0].tolist())


BINS=np.array([0,STEP,5*STEP,10*STEP,20*STEP,40*STEP,np.inf])


def bounds(x,b,y,k=8,step=STEP,cap=127):
    # Let m[i,j] bound how much higher j's offset can be than i's.
    n,d=x.shape
    need(x.dtype==b.dtype==np.float32 and np.max(abs(b))<=2 and
         np.min(x)>=0 and np.max(x)<=1 and cap*step<=2,'domain')
    need(np.array_equal(choices(x,b,k),y),'order')
    r=x.astype(float)+b
    row=np.arange(n)[:,None]
    outsider=np.ones((n,d),bool)
    outsider[row,y]=False
    rest=np.where(outsider)[1].reshape(n,d-k)
    i=np.hstack([y[:,:-1],np.broadcast_to(y[:,[-1]],rest.shape)])
    j=np.hstack([y[:,1:],rest])
    m=np.full((d,d),np.inf)
    np.minimum.at(m,(i,j),r[row,i]-r[row,j])
    need(np.min(m)>=-EPS,'roundoff')
    def close(a,limit,scale,pin):
        # Last vertex fixes the origin. Edges to and from it bound the magnitudes.
        v=np.full((d+1,d+1),limit,dtype=np.int64)
        v[:-1,:-1]=a.clip(0,2*limit).astype(np.int64)
        v[-1,pin]=v[pin,-1]=0
        np.fill_diagonal(v,0)
        for pivot in range(d+1):
            np.minimum(v,v[:,[pivot]]+v[[pivot],:],out=v)
        return v,scale
    near=m<=EPS
    pinned=np.where(near.any(0)|near.any(1))[0]
    inner,_=close(np.floor((m-EPS)/step),cap,step,pinned)
    outer,u=close(np.ceil((m+EPS)*2**28),2**29,2.**-28,[])
    # The shortest-path potential from i maximizes every d[j]-d[i]
    # simultaneously for that i. Subtract the zero vertex of that row.
    codes=inner[:-1,:-1]-inner[:-1,[-1]]
    need(np.abs(codes).max()<=cap and not np.any(codes[:,pinned]),'inner range')
    shifts=(codes*step).astype(np.float32)
    # Check each of the d witnesses against the exact protected comparisons.
    for delta in shifts:
        z=x+(b+delta)
        hi,lo=z[row,i],z[row,j]
        need(np.all((hi>lo)|((hi==lo)&(i<j))),'order witness')
    return inner[:-1,:-1]*step,outer[:-1,:-1]*u,shifts


def flips(x,b,y,g,k=8):
    # The bit for a position is existential. Offsets for distinct positions
    # can be incompatible. No simultaneous program is inferred.
    inner,outer,shifts=g
    need(np.array_equal(choices(x,b,k),y),'unmodified calls')
    row=np.arange(len(y))[:,None]
    r=x.astype(float)+b
    out=r.copy()
    out[row,y]=-np.inf
    lower=np.zeros(len(y),bool)
    upper=np.zeros(len(y),bool)
    count=np.zeros(len(b),int)
    for col in range(k):
        i=y[:,col]
        ref=r[np.arange(len(y)),i]
        lo=(inner[i]+out).max(1)>ref+EPS
        hi=(outer[i]+out).max(1)>=ref-EPS
        need(np.all(~lo|hi),'inverted reachability')
        lower|=lo
        upper|=hi
        count+=np.bincount(i[lo],minlength=len(b))
    best=shifts[count.argmax()]
    trial=choices(x,b+best,k)
    changed=(np.sort(trial)!=np.sort(y)).any(1)
    need(np.all(~changed|upper),'missed witness')
    return dict(n=len(y),guaranteed=int(lower.sum()),possible=int(upper.sum()),
                one_witness=int(changed.sum()),digest=sha256(best.tobytes()).hexdigest()),best


def fixtures():
    # Independent enumeration exercises ties, weak constraints and clipping.
    rng=np.random.default_rng(15988)
    d,k,cap=4,2,2
    tested=0
    for trial in range(8):
        a,b,c=[rng.integers(0,16,size=s).astype(np.float32)*STEP for s in [(9,d),(d,),(17,d)]]
        if trial%2:
            a*=1.21
            c*=1.23
        p,y=choices(a,b,k),choices(c,b,k)
        reachable=np.zeros(len(c),bool)
        for v in itertools.product(range(-cap,cap+1),repeat=d):
            u=b+np.array(v,np.float32)*STEP
            if np.array_equal(choices(a,u,k),p):
                reachable|=(np.sort(choices(c,u,k))!=np.sort(y)).any(1)
            tested+=1
        g=bounds(a,b,p,k,STEP,cap)
        for idx,actual in enumerate(reachable):
            q,_=flips(c[idx:idx+1],b,y[idx:idx+1],g,k)
            need(q['guaranteed']<=int(actual)<=q['possible'],'oracle')
    return tested
