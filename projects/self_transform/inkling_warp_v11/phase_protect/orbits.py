"""Construct the optimal numerical groups. + is 1, - is 2.
Rows of the reconstructed table are disjoint classes, one per command.
"""
import itertools
from functools import lru_cache

def require(b):
    if not b:raise ValueError('phase indices')

@lru_cache(None)
def permutations(m):
    require(m>0)
    if m==1:
        return {(1,):(2,),(2,):(1,)},{(1,):(2,),(2,):(1,)}
    z=(0,)*(m-1)
    u=(1,)*(m-1)
    v=(2,)*(m-1)
    f,g=permutations(m-1)
    edges={}
    rev={}
    for p in itertools.islice(itertools.product(range(3),repeat=m),1,None):
        a,x=p[0],p[1:]
        if not a:
            l,r=(1,)+f[x],(2,)+g[x]
        elif x==z:
            l,r=(3-a,)+u,(3-a,)+v
        elif x==u or x==v:
            l,r=(0,)+(v if x==u else u),(3-a,)+z
        else:
            l=(0,)+tuple((j+1)%3 for j in x)
            r=(3-a,)+tuple((j-1)%3 for j in x)
        edges[p]=(l,r)
        for b in (l,r):rev.setdefault(b,[]).append(p)
    require(edges.keys()==rev.keys() and all(len(w)==2 for w in rev.values()))
    first={}
    second={}
    for start in edges:
        if start in first:continue
        p=start
        target=edges[start][0]
        while p not in first:
            first[p]=target
            l,r=edges[p]
            second[p]=r if target==l else l
            left,right=rev[target]
            q=left if right==p else right
            l,r=edges[q]
            p,target=q,(l if r==target else r)
        require(p==start and first[p]==target)
    require(set(first.values())==set(second.values())==edges.keys())
    return first,second

def common(n):
    f,g=permutations(n-1)
    zero=(0,)*(n-1)
    yield ((0,)+zero,)
    yield ((1,)+zero,(2,)+zero)
    for x in f:
        yield ((0,)+x,(1,)+f[x],(2,)+g[x])

def relative(n,conditional=False):
    require(n>=2)
    for p in itertools.product(range(3),repeat=n-1):
        pts=[]
        for a in range(3):
            v=tuple((i+a)%3 for i in (0,)+p)
            if conditional and n>=3 and v[1]==v[0]:
                v=v[:-1]+((-v[-1])%3,)
            pts.append(v)
        yield tuple(pts)
