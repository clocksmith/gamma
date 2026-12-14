"""A plain scalar encoder, decoder and independent peel check for the
generated test. All trits are exponents in the multiplicative group of
three cube roots of 1. No finite-precision complex multiply is needed."""
from collections import defaultdict
import itertools,math
from graphs import need,edges,L,R,PAY,FAMILIES,cover_two

def degree_chain(rows,b,n):
    # Reconstruct by deleting vertices in parallel. The rate test in C is
    # a queue of individual deletions. Only terminal success should agree.
    need(len(rows)==len(b) and all(v in (0,1) for v in b))
    rest={i for i,p in enumerate(b) if p}
    live=set(range(n))
    out=[]
    while live:
        degree=[0]*n
        for j in rest:
            for v in rows[j]:degree[v]+=1
        gone={v for v in live if degree[v]<=2}
        if not gone:return None
        live-=gone
        out.extend(sorted(gone))
        rest={j for j in rest if gone.isdisjoint(rows[j])}
    need(not rest)
    return out


def mix(e,v):
    return sum((1 if j%2==0 else -1)*int(v[a]) for j,a in enumerate(e))%3


def assign(fam,seed,r,banned,label):
    rows=edges(fam,seed,r)
    need(len(label)==L-r and all(a in (0,1,2) for a in label))
    need(len(banned)==L and all(a in (-1,0,1,2) for a in banned))
    n=r+int(fam=='graph')
    priority=degree_chain(rows,[int(x!=-1) for x in banned],n)
    need(priority is not None)
    message=[0]*r+list(label)
    v=[0]*n
    index={w:i for i,w in enumerate(priority)}
    tasks=[[] for _ in range(n)]
    for j,(e,x) in enumerate(zip(rows,banned)):
        if x!=-1:tasks[min(e,key=index.get)].append(j)
    for u in reversed(priority):
        need(len(tasks[u])<=2)
        for phase in range(3):
            v[u]=phase
            if all((message[j]+mix(rows[j],v))%3!=banned[j] for j in tasks[u]):break
        else:raise ValueError('unsatisfied restriction')
    out=[(x+mix(e,v))%3 for e,x in zip(rows,message)]
    need(all(x!=y for x,y in zip(out,banned)))
    return out


def read(fam,seed,r,phases):
    need(len(phases)==L and all(v in (0,1,2) for v in phases))
    row=edges(fam,seed,r)
    if fam=='graph':
        # A pushed phase, times the conjugate of the next phase, on a path.
        a={row[0][0]:0}
        for z,(u,v) in zip(phases[:r],row[:r]):
            need(v not in a)
            a[v]=(a[u]-z)%3
        need(len(a)==r+1)
    else:a=phases[:r]
    return [(x-mix(e,a))%3 for x,e in zip(phases[r:],row[r:])]


def cover_pairs(s):
    whole=(1<<9)-1
    starts={0}
    for i,n in enumerate(s):
        forms=((1,0),(0,1),(1,1),(1,2))
        a,b=forms[i]
        bins=[0]*3
        for j in range(9):bins[(a*(j%3)+b*(j//3))%3]|=1<<j
        for _ in range(n):
            starts={prev|mask for prev in starts for mask in bins}
            if whole in starts:return False
    return True


def every_arm():
    for s in itertools.product(range(4),repeat=4):
        need(cover_pairs(s)==cover_two(s))
    # Small independent obstruction. Two parallel restrictions always clear.
    # With three, the command can fail. All endpoint patterns are legal here.
    need(degree_chain([(0,1)]*3,[1,1,0],2) is not None)
    need(degree_chain([(0,1)]*3,[1,1,1],2) is None)
    import random
    rng=random.Random(87472)
    checks=0
    for kind in FAMILIES:
        for seed in (0,14,31):
            for r in R:
                # Construct a two-degenerate sample with random commands and
                # signs, without conditioning on the resulting commands.
                ed=edges(kind,seed,r)
                v=list(range(r+(kind=='graph')))
                rng.shuffle(v)
                pop=[0]*len(v)
                forbid=[-1]*L
                ids=list(range(L))
                rng.shuffle(ids)
                for pos in ids:
                    minimum=min(v[i] for i in ed[pos])
                    if pop[minimum]<2:
                        forbid[pos]=rng.randrange(3)
                        pop[minimum]+=1
                label=[rng.randrange(3) for j in range(L-r)]
                value=assign(kind,seed,r,forbid,label)
                need(label==read(kind,seed,r,value))
                checks+=1
    return checks


if __name__=='__main__':
    print('Independent phase and linear recovery on generated labels',every_arm())
