"""Recompute inequalities from generating functions and all local triples."""
from itertools import combinations,product
from math import comb
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import sys,json

def need(t):
    if not t:raise ArithmeticError('certificate mismatch')

def polynomial(v):
    # A starting letter can be equal or adjacent to both centers, never opposite.
    # Count exact distances to both centers in each of six columns.
    dist={(0,0):1}
    for symbol in v:
        choices=[[(0,0),(1,1),(1,1)],[(0,1),(1,0)],[(1,1),(1,1)]][symbol]
        nxt=Counter()
        for (a,b),k in dist.items():
            for i,j in choices:nxt[a+i,b+j]+=k
        dist=nxt
    return [sum(k for (a,b),k in dist.items() if max(a,b)<=j) for j in range(4)]

def local(s):
    table={}
    for a in range(7):
        for b in range(7-a):
            result=polynomial([1]*a+[2]*b+[0]*(6-a-b))
            table[a+2*b,b]=result
            if a+2*b<=4:need(sum(result)>=36)
    need(s['table']==[[a,b]+v for (a,b),v in sorted(table.items())])
    B={0:0}
    for letter in range(6):
        for j,d in list(B.items()):
            if d<3:B[j+4**letter]=B[j+2*4**letter]=d+1
    need([sum(v<=i for v in B.values()) for i in range(4)]==s['ball']==[1,13,73,233])
    load={}
    for a,b in combinations(B,2):
        v=a^b
        n=v.bit_count()
        if n<5:continue
        need(n<=6 and a&b==0)
        twice=sum((v//(4**i))%4==3 for i in range(6))
        load[a,b]=table[n,twice][3]
        need(load[a,b]>=8)
    # Translate a common starting word to zero. Pairwise disjoint bit
    # differences make its coordinatewise majority unique.
    hist=Counter()
    for a,b,c in combinations(B,3):
        if (a,b) in load and (a,c) in load and (b,c) in load:
            hist[load[a,b]+load[a,c]+load[b,c]]+=1
            need(not ((a&b)|(a&c)|(b&c)))
    need(min(hist)==32 and s['min_extra']==8)
    return dict(sorted(hist.items()))

def graph(s):
    # For every possible e and intersection weight, enumerate the two caps
    # on counted triangles. No floating point spectral calculation.
    cases=0
    values={}
    for v in s['cases']:
        n=v['size']
        bound=v['exclusion']
        need(v['required']==36*n-224<=bound)
        seen=[]
        for e in range(comb(n,2)+1):
            if 16*n+2*e<13*(n%2)+3*n*n-6*e:continue
            seen.append(e)
            for x in range(8*e,20*e+1,4):
                # More than x-bound duplicates counted twice would be needed to fail.
                t=x-bound+1
                need(t>0 and (8*t>(x-8*e)*(n-2) or (6*t)**2>(2*e)**3))
                cases+=1
        need(min(seen)==v['edge_min'])
        values[n]=bound
    need(sorted(values)==list(range(7,20)))
    per_word=320
    # Certify all 4097 possible sizes. The one-center ball at radius
    # three alone suffices to lower bound duplication for large classes.
    for m in range(4097):
        if m>=20:
            need(m*233-4096>=36*m-224)
            continue
        for r in range(m+1):need(36*(m-r)+values.get(r,0)>=36*m-224)
    need(s['total']==(4096*4-224)*256-(per_word-36)*4096==726*4096)
    need(F(s['parity_min'])==F(726,256))
    return cases

def phase(s):
    # Construct the partition from the orbit description, permuting order.
    classes={}
    for v in product(range(3),repeat=6):
        tail=tuple((t-v[0])%3 for t in v[1:])
        key=(0,tail)
        if tail[0]<2 and sum(u*3**(3-i) for i,u in enumerate(tail[1:]))<13:
            key=(1,tail[1:],(v[0]-tail[0])%3)
        classes.setdefault(key,[]).append(v)
    need(Counter(map(len,classes.values()))=={3:217,2:39})
    cost=Counter();physical=0
    for c in classes.values():
        for word in product(range(3),repeat=6):
            cost[word]+=6-max(sum(x==y for x,y in zip(word,z)) for z in c)
    for x,c in cost.items():
        weight=1
        for z in x:
            weight*=sum(1 for i in range(2) for j in (0,1,1,2) if (j if i==0 else 2-j)==z)
        physical+=weight*c
    need(F(s['common'])==F(physical,8**6*256)<F(726,256))
    need(F(s['trits'])==F(sum(cost.values()),len(cost)*256)<F(726,256))
    need(Counter(cost.values())=={int(k):v for k,v in s['hist'].items()})
    need(F(s['worst'])==F(max(cost.values()),256)>F(726,256))
    return len(cost)

def check():
    data=json.loads(Path(sys.argv[1]).read_bytes())
    print('Shared origin triples by total intersection count',local(data['intersections']))
    print('Graph cases',graph(data['lower']))
    print('Phase starts',phase(data['upper']))
    print('Same physical starts',data['upper']['common'],'vs',data['lower']['parity_min'])
if __name__=='__main__':check()
