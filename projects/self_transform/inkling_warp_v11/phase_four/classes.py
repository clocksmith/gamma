"""All possible message classes seen from the corners, then an attaining partition."""
from itertools import product
from functools import lru_cache
import json

def need(x):
    if not x:raise ValueError('covering proof')

def observed(t):
    return [tuple(reversed(x)) for x in product(*([range(3)]*t+[range(2)]*(4-t)))]

def dist(x,z):
    return 9 if any(abs(k-h)>1 for k,h in zip(x,z)) else sum(k!=h for k,h in zip(x,z))

def costs(t,pts):
    weight=[sum(c==1 for c in x[4-t:]) for x in pts]
    masks=[sum(1<<i for i,w in enumerate(weight) if w==h) for h in range(t+1)]
    cone=[]
    for cell in pts:
        d=[dist(cell,x) for x in pts]
        cone.append([sum(1<<i for i,v in enumerate(d) if v>k) for k in range(4)])
    def grade(members):
        plain=prior=0
        for j in range(4):
            mask=(1<<len(pts))-1
            for i in members:mask&=cone[i][j]
            plain+=mask.bit_count()
            prior+=sum((mask&layer).bit_count()<<h for h,layer in enumerate(masks))
        return plain,prior
    return weight,tuple(m.bit_count() for m in masks),grade

def candidate_classes(t,pts):
    vertices=list(product((0,2),repeat=t))
    u=[sum(1<<j for j,z in enumerate(vertices) if all(abs(a-b)<2 for a,b in zip(z,x[4-t:]))) for x in pts]
    compatible=[[i for i,m in enumerate(u) if m>>j&1] for j in range(len(vertices))]
    def visit(remaining,chosen):
        if not remaining:yield chosen;return
        first=(remaining&-remaining).bit_length()-1
        for i in compatible[first]:
            if u[i]&remaining==u[i]:yield from visit(remaining^u[i],chosen+(i,))
    yield from visit((1<<len(vertices))-1,())

def lower(q,price):
    @lru_cache(None)
    def value(a):
        if not any(a):return (0,())
        j=max(i for i,b in enumerate(a) if b)
        results=[]
        for k,v in price.items():
            if not k[j]:continue
            b=tuple(x-y for x,y in zip(a,k))
            if min(b)<0:continue
            h,p=value(b)
            results.append((h+v,(k,)+p))
        return min(results,default=(10**10,()))
    return value(q)

def pack(q,candidates,n):
    from collections import Counter
    need_count=Counter(q)
    allsets=[[] for _ in range(n)]
    for shape,c in candidates:
        item=(shape,c,sum(1<<i for i in c))
        for i in c:allsets[i].append(item)
    def visit(y,path):
        if not y:return path
        pool=None
        for i in range(n):
            if not (y>>i)&1:continue
            choices=[item for item in allsets[i] if item[2]&y==item[2] and need_count[item[0]]]
            if not choices:return
            if pool is None or len(choices)<len(pool):pool=choices
        for shape,c,bits in pool:
            need_count[shape]-=1
            v=visit(y^bits,path+[c])
            need_count[shape]+=1
            if v:return v
    return visit((1<<n)-1,[])

def unrestricted(t):
    pts=observed(t)
    weight,req,grade=costs(t,pts)
    minimum=[{},{}]
    winners={}
    counts={}
    for choice in candidate_classes(t,pts):
        shape=tuple(sum(weight[i]==k for i in choice) for k in range(t+1))
        counts[shape]=1+counts.get(shape,0)
        s=grade(choice)
        if all(v<=d.get(shape,v) for d,v in zip(minimum,s)):
            if any(v<d.get(shape,v+1) for d,v in zip(minimum,s)):winners[shape]=[]
            winners.setdefault(shape,[]).append(choice)
        for d,v in zip(minimum,s):
            if v<d.get(shape,10**9):
                d[shape]=v
                winners[shape]=[c for c in winners.get(shape,[]) if grade(c)==s]
    b=[lower(req,d) for d in minimum]
    need(b[0][0]<10**9 and b[1][0]<10**9)
    # It suffices to find one exact cover attaining both independent bounds.
    alternatives=[]
    for demand in [b[0][1],b[1][1]]:
        eligible=[(k,c) for k in sorted(set(demand)) for c in winners[k]
                      if grade(c)==tuple(d[k] for d in minimum)]
        witness=pack(demand,eligible,len(pts))
        if witness:alternatives.append(witness);break
    need(alternatives)
    c=alternatives[0]
    need(len(c)==16 and sorted(i for group in c for i in group)==list(range(len(pts))))
    out=[next(i for i,a in enumerate(c) if v in a) for v in range(len(pts))]
    return dict(t=t,points=len(pts),multiplicity=req,partitions=sum(counts.values()),
               profiles=[dict(shape=k,price=[p[k] for p in minimum],size=counts[k]) for k in sorted(counts)],
               bound=[u[0] for u in b],code=out)

def both_pairs(t):
    """All independent pairings. A 2 by 2 pair needs both parities."""
    # Prices have denominators 4 * summed start mass for two coordinates.
    @lru_cache(None)
    def price(k):
        w=list(product(*([range(2)]*(2-k)+[range(3)]*k)))
        x=[1<<sum(q==1 for q in c[2-k:]) for c in w]
        front=[i for i,y in enumerate(w) if max(y)<2]
        rest=[i for i in range(len(w)) if i not in front]
        best=[10**9]*2
        for digits in product(range(4),repeat=len(rest)):
            dec=dict(zip(front,range(4)));dec.update(zip(rest,digits))
            values=[min(dist(c,u) for j,u in enumerate(w) if dec[j]==v) for c in w for v in range(4)]
            if max(values)>2:continue
            best=[min(h,k) for h,k in zip(best,[sum(values),sum(a*x[i//4] for i,a in enumerate(values))])]
        return list(zip(best,[len(w)*4,sum(x)*4]))
    scores=[]
    for first in range(3):
        if t-first not in range(3):continue
        h=[]
        for (a,m),(b,n) in zip(price(first),price(t-first)):
            need(m*n%(16)==0)
            h.append(a*n+b*m)
        scores.append(h)
    return list(map(min,zip(*scores)))

if __name__=='__main__':
    print(json.dumps([dict(unrestricted(t),pairs=both_pairs(t)) for t in (2,3,4)],indent=2))
