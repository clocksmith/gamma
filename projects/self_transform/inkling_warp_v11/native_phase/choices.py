"""Enumerate assignments, not histories of pairings. All counts are unbounded integers."""
from math import comb,prod
import numpy as np

class Capacity(ValueError):pass
def need(ok,why):
    if not ok:raise ValueError(why)

def bins(row,free=None):
    # Same unsigned magnitude before a different sign. Never pair across exponents.
    x=np.arange(len(row)) if free is None else np.flatnonzero(free)
    w=row[x]
    z=(((w&32766)|(w>>15))<<1)|(w&1)
    p=np.argsort(z,kind='stable')
    order=x[p]
    z=z[p]
    i=np.flatnonzero((z[1:]-z[:-1]==1)&((z[1:]&1)==1))+1
    a=np.searchsorted(z,z[i-1])
    b=np.searchsorted(z,z[i],side='right')
    return order,list(zip(a.tolist(),(i-a).tolist(),(b-i).tolist(),strict=True))

def subset(n,k,r):
    """Increasing positions by the combinatorial number system."""
    need(0<=k<=n and 0<=r<comb(n,k),'subset rank')
    q=[]
    while k:
        lo,hi=k-1,n
        while hi-lo>1:
            mid=(lo+hi)//2
            if comb(mid,k)<=r:lo=mid
            else:hi=mid
        q.append(lo)
        r-=comb(lo,k)
        k-=1
        n=lo
    need(not r,'residual rank')
    return q[::-1]

def rank(x):return sum(comb(i,k) for k,i in enumerate(x,1))

def ball(n,K):
    if K>1<<n:raise Capacity('not enough free positions')
    v=0
    for k in range(n+1):
        v+=comb(n,k)
        if v>=K:return k
    raise ValueError('inconsistent capacities')

def binary(n,K,r=None,bits=None,plain=False):
    # Return minimum subset size sufficient for all K values, plus code or inverse rank.
    t=(K-1).bit_length() if plain else ball(n,K)
    if t>n:raise Capacity('not enough bits')
    if bits is None:
        need(0<=r<K,'code range')
        if plain:return t,[k for k in range(t) if r>>k&1]
        for j in range(t+1):
            c=comb(n,j)
            if r<c:return t,subset(n,j,r)
            r-=c
    else:
        need(bits==sorted(set(bits)) and len(bits)<=t and all(0<=v<n for v in bits),'bad indices')
        x=(sum(1<<b for b in bits) if plain else
           sum(comb(n,j) for j in range(len(bits)))+rank(bits))
        need(x<K,'noncanonical subset')
        return t,x
    raise ValueError('rank too large')

def plans(groups,K):
    if K==1:return [[1]],0
    n=sum(min(a,b) for _,a,b in groups)
    if not n:raise Capacity('no opposite word')
    if K<=1<<n:bound=ball(n,K)
    else:
        # Disjoint positions may be insufficient even though general pairings fit.
        if K>prod(comb(a+b,a) for _,a,b in groups):
            raise Capacity('too few balanced assignments')
        bound=n
    ways=[[1]+[0]*bound]
    for _,a,b in groups:
        prev=ways[-1]
        cur=prev.copy()
        for k in range(1,min(a,b,bound)+1):
            f=comb(a,k)*comb(b,k)
            for i in range(k,bound+1):cur[i]+=prev[i-k]*f
        ways.append(cur)
    acc=0
    for t,c in enumerate(ways[-1]):
        acc+=c
        if acc>=K:return ways,t
    raise Capacity('unreachable rank')

def assignments(groups,K,r=None,bits=None):
    """Encode a rank to turns or recover a rank from the positions that changed."""
    ways,t=plans(groups,K)
    if bits is None:
        need(0<=r<K,'code index')
        if r==0:return t,[]
        for left,n in enumerate(ways[-1]):
            if r<n:break
            r-=n
        out=[]
        for g in reversed(range(len(groups))):
            if left==0:break
            origin,a,b=groups[g]
            for k in range(min(left,a,b)+1):
                sub=ways[g][left-k]
                size=comb(a,k)*comb(b,k)*sub
                if r>=size:
                    r-=size
                    continue
                if k:
                    f,r=divmod(r,sub)
                    high,low=divmod(f,comb(a,k))
                    left-=k
                    out.extend((origin+x,origin+a+y) for x,y in
                               zip(subset(a,k,low),subset(b,k,high),strict=True))
                break
        need(not left and not r,'unrank suffix')
        return t,out
    mask=set(bits)
    pairs=len(mask)//2
    need(len(mask)==len(bits)==2*pairs and pairs<=t,'permutation weight')
    if not pairs:return t,0
    code=sum(ways[-1][:pairs])
    left=pairs
    for g in reversed(range(len(groups))):
        if left==0:break
        origin,a,b=groups[g]
        low=[i for i in range(a) if origin+i in mask]
        high=[i for i in range(b) if origin+a+i in mask]
        k=len(low)
        need(k==len(high) and k<=left,'unbalanced bin')
        for j in range(k):code+=comb(a,j)*comb(b,j)*ways[g][left-j]
        if k:
            left-=k
            code+=(rank(high)*comb(a,k)+rank(low))*ways[g][left]
    need(left==0 and code<K,'out-of-range rank')
    return t,code

def turn(row,free,K,value,method):
    """For a forward value return the changed columns. For a list, return the source index."""
    encode=type(value) is int
    if K==1:
        need(value==0 if encode else not len(value),'extraneous information')
        return 0,[] if encode else 0
    if method=='single':
        order=np.flatnonzero(free)
        order=order[np.argsort(row[order]&32767,kind='stable')]
    else:order,groups=bins(row,free)
    # Inverse input consists of column addresses, the coordinates of the low-bit changes.
    if not encode:
        lookup=np.full(len(row),-1)
        lookup[order]=np.arange(len(order))
        bits=sorted(lookup[value].tolist())
        need(not bits or bits[0]>=0,'touched protected index')
    if method=='phase':
        t,answer=assignments(groups,K,r=value) if encode else assignments(groups,K,bits=bits)
        if encode:
            # Exchanging the two values is the integer quarter turn around the high corner.
            return t,order[[c for pair in answer for c in pair]]
        return t,answer
    if method=='single':
        t,x=binary(len(order),K,r=value) if encode else binary(len(order),K,bits=bits)
        return t,order[x] if encode else x
    need(method in ('pairs','straight'),'choice method')
    disjoint=[(o+i,o+a+i) for o,a,b in groups for i in range(min(a,b))]
    if encode:
        t,x=binary(len(disjoint),K,r=value,plain=method=='straight')
        return t,order[[p for i in x for p in disjoint[i]]]
    touched=set(bits)
    fields=[i for i,(x,y) in enumerate(disjoint) if x in touched and y in touched]
    need(len(fields)*2==len(bits),'inconsistent pair')
    return binary(len(disjoint),K,bits=fields,plain=method=='straight')
