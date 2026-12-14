"""Exhaust products up to normalization by an entire corner's label permutation."""
from functools import lru_cache
from itertools import product
from collections import Counter
from pathlib import Path
import json
import recount as rc
from recount import need

def group(i):
    if i==5:
        # Matrix-free action on two fourth roots, with conjugation on the second.
        units=(1,1j,-1,-1j)
        def compose(x,y):
            z,w=units[x%4],units[x//4]
            a,b=units[y%4],units[y//4]
            return units.index(z*a)+4*units.index(w*(b.conjugate() if z.imag else b))
        return tuple(tuple(compose(x,y) for y in range(16)) for x in range(16))
    rad=[(16,),(8,2),(4,4),(4,2,2),(2,2,2,2)][i]
    words=[tuple(reversed(w)) for w in product(*(range(k) for k in reversed(rad)))]
    return tuple(tuple(words.index(tuple((u+v)%m for u,v,m in zip(x,y,rad))) for y in words) for x in words)

def full(G):
    # Label the sixteen corner destinations by subsets. Retain only complete
    # permutations. The product in those labels uniquely determines the
    # search through the remaining endpoints.
    def grow(path,initial):
        if len(path)==4:yield path,initial;return
        for z in range(1,16):
            block=initial+tuple(G[x][z] for x in initial)
            if len(set(block))==len(block):yield from grow(path+(z,),block)
    return dict(grow((),(0,)))

@lru_cache(None)
def quotients(i):
    counts=Counter()
    G=group(i)
    for naming in full(G).values():
        lookup={v:k for k,v in enumerate(naming)}
        law=tuple(tuple(lookup[G[x][y]] for y in naming) for x in naming)
        counts[law]+=1
    return counts

def allowed(m,law):
    # Test whole four-element tuples, with either endpoint selected on
    # every subset of ternary coordinates. Each mixed corner must cover.
    raw=tuple(1<<j for j in range(4))
    end=[j for j in range(4) if m>>j&1]
    @lru_cache(None)
    def maps(w):
        names=[0]
        for u in w:names+= [law[y][u] for y in names]
        return len(set(names))==16
    def choices(j,roster,power):
        if j==len(end):
            yield roster[-1],power
            return
        n=end[j]
        for val in range(1,16):
            ins=[r[:n]+(val,)+r[n+1:] for r in roster]
            if all(maps(a) for a in ins):
                yield from choices(j+1,roster+ins,power and law[val][raw[n]]==0)
    yield from choices(0,[raw],True)

@lru_cache(None)
def layout(m):
    coords=sorted(range(4),key=lambda i:m>>i&1)
    t=m.bit_count()
    P=rc.shape(t)[0].tolist()
    seq=[]
    for q in P:
        v=[0]*4
        for n,i in enumerate(coords):
            v[i]=([1,0,2] if m>>i&1 else [0,1])[q[n]]
        seq.append(v)
    return seq

def cost(m,law,lo,hi):
    rows=[[] for j in range(16)]
    A,B,C,D=([0,h,k] for h,k in zip(lo,hi))
    for index,(a,b,c,d) in enumerate(layout(m)):
        rows[law[law[law[A[a]][B[b]]][C[c]]][D[d]]].append(index)
    scores=rc.prices(m.bit_count())
    u=v=0
    for row in rows:
        x,y=scores[tuple(row)]
        u+=x;v+=y
    return u,v

def check(i,m,records):
    lines=records[0],records[1]
    best=[[100000,100000],[100000,100000]]
    counts=[0,0]
    scanned=0
    for law,n in quotients(i).items():
        for tail,linear in allowed(m,law):
            scanned+=1
            a,b=cost(m,law,(1,2,4,8),tail)
            for j in ((0,1) if linear else (1,)):
                counts[j]+=n
                best[j][0]=min(best[j][0],a)
                best[j][1]=min(best[j][1],b)
    G=group(i)
    for j,line in enumerate(lines):
        need(counts[j]==line[0] and best[j]==line[1:3] and len(line)==19)
        for objective in range(2):
            u=line[3+objective*8:11+objective*8]
            need(all(((m>>k)&1)==(u[2*k+1]!=0) for k in range(4)))
            need(j or all(not G[x][y] for x,y in zip(u[::2],u[1::2]) if y))
            need(cost(m,G,u[::2],u[1::2])[objective]==best[j][objective])
    return scanned

def run():
    rows={}
    for row in Path('groups.txt').read_text().splitlines():
        i,m,k,*values=map(int,row.split())
        item=rows.setdefault((i,m),{})
        need(k in (0,1) and k not in item)
        item[k]=values
    required={(i,m) for i in range(6) for m in range(16) if m.bit_count()>=2 and (i==5 or m in (12,14,15))}
    need(set(rows)==required)
    out={}
    for i in range(6):
        n=sum(check(i,m,r) for (j,m),r in rows.items() if i==j)
        out[i]=dict(orbits=len(quotients(i)),tested=n,shapes={})
        for t in range(2,5):
            active=[r for (j,m),r in rows.items() if i==j and m.bit_count()==t]
            out[i]['shapes'][t]={}
            for k in (0,1):
                out[i]['shapes'][t][k]=dict(total=sum(r[k][0] for r in active),
                         best=[min(r[k][l] for r in active) for l in (1,2)])
    return out

if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
