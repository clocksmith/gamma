"""A finite alphabet proof and larger-block bounds for bit-parity observation."""
import itertools as it
from collections import Counter
import math


def tag(v):
    if len(v)==1:return v[0]&1
    if len(v)==2:return sum(v)%5
    a,b,c=v
    return (a^c)+4*(b^c)


def code3(origin,symbol):
    a,b,c=origin
    steps=(0,1,2)
    options=[]
    for new_c in (c^flip for flip in steps):
        x=(symbol&3)^new_c
        y=(symbol>>2)^new_c
        d=(a^x,b^y,c^new_c)
        if 3 not in d:
            options.append((sum(s!=0 for s in d),d,(x,y,new_c)))
    return min(options)


def check(p):
    """Independently enumerate reachable sets and minimum all-start covering classes."""
    inputs=list(it.product(range(4),repeat=p))
    outputs={u:0 for u in inputs}
    hist=Counter()
    moves=Counter()
    for j,u in enumerate(inputs):
        options={}
        for d in it.product(range(3),repeat=p):
            v=tuple(a^b for a,b in zip(u,d,strict=True))
            outputs[v]|=1<<j
            options.setdefault(tag(v),[]).append(v)
        assert set(options)==set(range([0,2,5,16][p]))
        for s,w in options.items():
            hist[len(w)]+=1
            cost=min(sum(i!=j for i,j in zip(u,v,strict=True)) for v in w)
            if p==3:
                n,d,z=code3(u,s)
                assert z in w and n==cost and 3 not in d and tag(z)==s
            moves[cost]+=1
    # A message class must intersect every reachable set. Translate one chosen
    # observation to zero by pairwise XOR, which preserves the allowed moves.
    cover=list(outputs.values())
    full=(1<<len(inputs))-1
    for n in range(1,6):
        count=0
        for tail in it.combinations(cover[1:],n-1):
            m=cover[0]
            for x in tail:m|=x
            count+=m==full
        if count:break
    assert n==p+1 and len(inputs)//n==len(options)
    return dict(p=p,states=len(inputs),minimum=n,minimum_sets_containing_zero=count,
         symbols=len(options),possible_outputs=dict(hist),minimum_moves=dict(moves))


def bound(pmax=128):
    lower=1
    best=linear=(1,1)
    def better(v,w):
        return v if pow(v[0],w[1])>pow(w[0],v[1]) else w
    for p in range(1,pmax+1):
        lower=(lower*4+2)//3
        if p==4:lower=max(lower,7)  # See proof and finite audit.
        choices=4**p//lower
        best=better((choices,p),best)
        linear=better((1<<(choices.bit_length()-1),p),linear)
        yield dict(p=p,minimum=lower,choices=choices,
            unrestricted=best,binary=linear)


def check_four():
    # Assign indices 0..5 to six points. Forbidding a value in one
    # column must leave at least four points for its three other columns.
    # Every column therefore contains >=2 disjoint equal-symbol pairs.
    pairs=list(it.combinations(range(6),2))
    groups=[]
    for k in (2,3):
        for g in it.combinations(pairs,k):
            if len({x for pair in g for x in pair})==2*k:groups.append(g)
    # Each pair in a column must intersect every pair in another column.
    # Otherwise two removals leave at most two points for the last two columns.
    adjacent=[[i for i,u in enumerate(groups) if i>j and all(set(e)&set(f) for e in u for f in v)] for j,v in enumerate(groups)]
    totals=Counter()
    def visit(level,permitted):
        totals[level]+=1
        for i in permitted:visit(level+1,permitted.intersection(adjacent[i]))
    visit(0,set(range(len(groups))))
    assert totals[4]==0 and totals[3]>0
    return dict(possible_columns=len(groups),sets=dict(totals),minimum=7)


def report():return dict(blocks=[check(i) for i in (1,2,3)],four=check_four(),bounds=list(bound()))


if __name__=='__main__':
    import json
    print(json.dumps(report(),sort_keys=True,indent=2))
