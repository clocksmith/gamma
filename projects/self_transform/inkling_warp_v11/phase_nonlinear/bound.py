"""Integer lower bound on arbitrary partitions. Only the phase decoder is imported."""
from collections import Counter
from itertools import product
from fractions import Fraction as F
from math import isqrt,comb
import json
from pathlib import Path
import alphabets

def test(v):
    if not v:raise ValueError('finite proof')

def legal(v):
    return not v & (v>>1) & 0x555
def overlaps():
    balls=[set(v for v in range(4096) if legal(v) and v.bit_count()<=i) for i in range(4)]
    test(list(map(len,balls))==[1,13,73,233])
    result={}
    for v in range(4096):
        h=v.bit_count()
        both=(v&(v>>1)&0x555).bit_count()
        key=(h,both)
        costs=[sum((u^v) in b for u in b) for b in balls]
        test(result.setdefault(key,costs)==costs)
        if h<=4:test(sum(costs)>=36)
        if h in (5,6):test(costs[:3]==[0,0,0] and costs[3]==[20,12,8,8][both])
        if h>6:test(sum(costs)==0)
    # Possible coordinate-overlap counts within a triangle. Bits cannot coincide.
    triples=[]
    for sizes in [(2,3,3),(3,3,3)]:
        for hits in product(range(4),repeat=3):
            if sum(hits)>4:continue
            if any(hits[(i-1)%3]+hits[i]>sizes[i] for i in range(3)):continue
            row=[result[sizes[i]+sizes[(i+1)%3],hits[i]][3] for i in range(3)]
            test(sum(row)-24>=8)
            triples.append([list(sizes),list(hits),row])
    return dict(ball=list(map(len,balls)),table=[[h,k,*v] for (h,k),v in sorted(result.items())],
            abstract_triangles=len(triples),min_extra=min(sum(a[2]) for a in triples)-24)

def graph():
    report=[]
    for n in range(7,20):
        want=36*n-224
        lo=(3*n*n-16*n+13*(n%2)+7)//8
        data=[]
        for e in range(lo,comb(n,2)+1):
            triangles=isqrt((2*e)**3)//6
            claim=8*e-(triangles*max(n-10,0))//(n-2)
            test(claim>=want)
            data.append(claim)
        report.append(dict(size=n,edge_min=lo,required=want,exclusion=min(data)))
    test(36*6-224<=0 and 233*20-4096>=36*20-224 and 233>36)
    # Sum the four missed volumes over 256 classes, including unequal sizes.
    a=256*(4*4096-224)+(36-sum([1,13,73,233]))*4096
    test(a==726*4096)
    return dict(cases=report,total=a,parity_min=str(F(a,256*4096)))

def count():
    cells=alphabets.tri(6)
    starts=list(product(range(3),repeat=6))
    test(len(cells)==256 and sorted(v for c in cells for v in c)==starts)
    # x in 0,1, y in 0,1,1,2. A repeated index gives its probability twice.
    for width in (2,3):
        code=lambda x,y:1+(-1)**x*(y-1)
        for x in range(width):
            for y in range(3):
                test({code(i,j) for i in range(width) for j in range(3)
                      if abs(x-i)+abs(y-j)<=1}==set(range(3)))
        test(Counter((x,y%2) for x,y in product((0,1),(0,1,1,2)))=={a:2 for a in product(range(2),repeat=2)})
        test(Counter(code(x,y) for x,y in product((0,1),(0,1,1,2)))=={0:2,1:4,2:2})
    def cost(x):return sum(min(sum(i!=j for i,j in zip(x,b)) for b in c) for c in cells)
    C=list(map(cost,starts))
    weights=[2**s.count(1) for s in starts]
    test(sum(weights)==4096)
    common=F(sum(k*v for k,v in zip(C,weights)),4096*256)
    random=F(sum(C),729*256)
    target=F(726,256)
    free=F(int(Path('../phase_bank/relax.txt').read_text().split()[1]),256)
    test(free<common<target and free<random<target and max(C)>726)
    return dict(classes=len(cells),common=str(common),common_total=int(common*4096*256),
                trits=str(random),worst=str(F(max(C),256)),hist=dict(Counter(C)),
                common_gap=str(target-common),shared_shift_gap=str(target-random),two_axes=str(free))

def result():
    return dict(intersections=overlaps(),lower=graph(),upper=count())

if __name__=='__main__':print(json.dumps(result(),indent=2,sort_keys=True))
