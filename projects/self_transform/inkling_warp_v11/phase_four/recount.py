"""Independent count by partitioning the ternary cube, then filling binary positions."""
from functools import lru_cache
from itertools import product,combinations
from collections import defaultdict
import json,math
import numpy as np

def need(t):
    if not t:raise ValueError('proof disagreement')

def allclasses(t):
    # A label class selects a tiling by disjoint faces of the t-dimensional
    # Boolean cube. Binary coordinates can be assigned after tiling it.
    B=1<<(4-t)
    Q=list(product(range(2),repeat=t))
    def cell(f):
        return sum(x*3**j for j,x in enumerate(f))
    blocks={}
    for word in product(range(3),repeat=t):
        m=sum(2**i for i,x in enumerate(Q) if all(a==1 or a==2*b for a,b in zip(word,x)))
        blocks[m]=cell(word)*B
    def partitions(rem):
        if not rem:yield ();return
        # Cover the highest-indexed remaining corner. Enumerate its 2^t subfaces.
        point=Q[rem.bit_length()-1]
        for w in product(*[(1,2*b) for b in point]):
            m=lookup[w]
            if m|rem!=rem:continue
            for suffix in partitions(rem-m):yield (blocks[m],)+suffix
    lookup={tuple((v//B)//(3**k)%3 for k in range(t)):key for key,v in blocks.items()}
    for cover in partitions(2**len(Q)-1):
        for binary in product(range(B),repeat=len(cover)):
            yield tuple(sorted(x+y for x,y in zip(cover,binary)))

def shape(t):
    ar=[2]*(4-t)+[3]*t
    pts=np.array([[(i//math.prod(ar[:j]))%ar[j] for j in range(4)] for i in range(math.prod(ar))])
    h=(pts[:,4-t:]==1).sum(axis=1)
    delta=abs(pts[:,None,:]-pts[None,:,:])
    dist=np.where(delta.max(axis=2)>1,99,delta.sum(axis=2)).astype('u1')
    return pts,h,dist

@lru_cache(None)
def prices(t):
    pts,h,D=shape(t)
    bysize=defaultdict(list)
    for r in allclasses(t):bysize[len(r)].append(r)
    price={}
    for width,items in bysize.items():
        for start in range(0,len(items),1024):
            subset=items[start:start+1024]
            z=np.array(subset)
            low=D[z].min(axis=1)
            need(low.max()<=4)
            first=low.sum(1).tolist()
            second=(low@(1<<h)).tolist()
            price.update(zip(subset,zip(first,second)))
    return price

def relax(profiles,counts):
    # Allow repetitions unrestrictedly, then require exactly the right
    # counts of each dimension after selecting sixteen classes.
    d={tuple(0 for _ in counts):(0,0)}
    for step in range(16):
        nxt={}
        for state,(v,w) in d.items():
            for c,(a,b) in profiles.items():
                key=tuple(i+j for i,j in zip(state,c))
                if any(y>x for x,y in zip(counts,key)):continue
                was=nxt.get(key,(10**8,10**8))
                nxt[key]=(min(was[0],v+a),min(was[1],w+b))
        d=nxt
    return d[counts]

def paircheck(t):
    # For an independent pair, solve the smaller problem using the same
    # corner-cover recurrence on the physical points themselves.
    def one(k):
        ar=[3]*k+[2]*(2-k)
        pts=list(product(*[range(s) for s in ar]))
        w=[(1<<sum(i==1 for i in a[:k])) for a in pts]
        scores=[[],[]]
        for i in range(1,5):
            for ind in combinations(range(len(pts)),i):
                costs=[]
                for v in pts:
                    options=[sum(a!=b for a,b in zip(v,pts[j])) for j in ind
                             if max(abs(a-b) for a,b in zip(v,pts[j]))<=1]
                    if not options:break
                    costs.append(min(options))
                if len(costs)==len(pts):
                    g=sum(1<<x for x in ind)
                    scores[0].append((g,sum(costs)))
                    scores[1].append((g,sum(a*b for a,b in zip(costs,w))))
        ans=[]
        for j,values in enumerate(scores):
            @lru_cache(None)
            def select(m,n):
                if not n:return 0 if not m else 10**8
                return min([a+select(m^g,n-1) for g,a in values if m&g==g]+[10**8])
            ans.append((select((1<<len(pts))-1,4),4*(len(w) if not j else sum(w))))
        return ans
    return [min(a[0]*b[1]+a[1]*b[0] for a,b in ((one(x)[j],one(t-x)[j])
                    for x in range(3) if t-x in range(3))) for j in range(2)]

def check(row):
    t=row['t']
    pts,h,D=shape(t)
    demand=tuple(int((h==k).sum()) for k in range(t+1))
    seen={};amount=defaultdict(int)
    ih=h.tolist()
    for s,(a,b) in prices(t).items():
        sizes=[0]*(t+1)
        for j in s:sizes[ih[j]]+=1
        g=tuple(sizes)
        amount[g]+=1
        u,v=seen.get(g,(a,b))
        seen[g]=min(u,a),min(v,b)
    need(len(prices(t))==row['partitions'] and list(demand)==row['multiplicity'])
    need([dict(shape=list(k),price=list(seen[k]),size=amount[k]) for k in sorted(seen)]==row['profiles'])
    target=relax(seen,demand)
    need(list(target)==row['bound'] and paircheck(t)==row['pairs'])
    labels=np.array(row['code'])
    need(len(labels)==len(pts) and set(labels)==set(range(16)))
    turns=np.array([1,1j,-1,-1j])
    # Check the concrete realization relative to two pair phases.
    u=turns[(pts[:,0]+2*pts[:,1])%4];v=turns[(pts[:,2]+2*pts[:,3])%4]
    a=turns[(labels%4-pts[:,0]-2*pts[:,1])%4]
    b=turns[(labels//4-pts[:,2]-2*pts[:,3])%4]
    back=np.array([list(turns).index(x)+4*list(turns).index(y) for x,y in zip(u*a,v*b)])
    need(np.array_equal(back,labels))
    m=np.stack([D[:,back==k].min(axis=1) for k in range(16)],axis=1)
    need(m.max()<=4 and (m.sum(),(m.sum(1,dtype=np.int64)*(1<<h)).sum())==target)
    return t,len(prices(t)),target
if __name__=='__main__':
    with open('classes.json') as f:
        for row in json.load(f):print(check(row))
