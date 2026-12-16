"""One group of active experts per physical layer under an exact byte budget."""
from hashlib import sha256
from itertools import accumulate
from math import isfinite

UNIT=746496
UNITS=64*(6*20+11*4)
ARMS=('uniform','visits','energy','cover')


def validate(banks):
    if not(len(banks)==24 and all(8<=len(a)<=128 and a==sorted(set(a))
            and all(type(x)==int and 0<=x<128 for x in a) for a in banks)):
        raise ValueError('expert bank')
    if sum(len(a)*(6 if i<20 else 11) for i,a in enumerate(banks))!=UNITS:
        raise ValueError('size')


def packet(banks):
    validate(banks)
    mask=b'Rplace01'+b''.join(sum(1<<j for j in a).to_bytes(16,'little') for a in banks)
    return mask+sha256(mask).digest()


def unpack(b):
    if len(b)!=424:raise ValueError('length')
    masks=[int.from_bytes(b[k:k+16],'little') for k in range(8,392,16)]
    table=[[e for e in range(128) if m>>e&1] for m in masks]
    if packet(table)!=b:raise ValueError('packet')
    return table


def allocation(values,cut,budget,base=8,costs=(6,11)):
    """Exact allocation on fixed diminishing gain curves, with equal total bytes."""
    n=len(values)
    if not 0<cut<n:raise ValueError('cut')
    for curve in values:
        if len(curve)<base or any(v<0 or not isfinite(v) for v in curve):
            raise ValueError('gain')
        if any(a<b for a,b in zip(curve,curve[1:])):raise ValueError('order')
    groups=[range(cut),range(cut,n)]
    remaining=budget-base*(cut*costs[0]+(n-cut)*costs[1])
    ranked=[sorted((-values[i][j],i,j) for i in g for j in range(base,len(values[i]))) for g in groups]
    scores=[list(accumulate((-z[0] for z in part),initial=0.)) for part in ranked]
    options=[]
    for a,s in enumerate(scores[0]):
        b,offset=divmod(remaining-a*costs[0],costs[1])
        if offset==0 and 0<=b<len(scores[1]):
            options.append((s+scores[1][b],a,b))
    if not options:raise ValueError('budget')
    _,na,nb=max(options)
    sizes=[base]*n
    for seq,num in zip(ranked,(na,nb),strict=True):
        for _,i,j in seq[:num]:
            if j!=sizes[i]:raise ValueError('gap')
            sizes[i]+=1
    return sizes


def build(arm,rankings):
    if len(rankings)!=24 or arm not in ARMS:raise ValueError('shape')
    data=[r['visits' if arm=='uniform' else arm] for r in rankings]
    sizes=[64]*24 if arm=='uniform' else allocation([r['gain'] for r in data],20,UNITS)
    for r in data:
        if sorted(r['order'])!=list(range(128)) or len(r['gain'])!=128:raise ValueError('ranking')
    banks=[sorted(r['order'][:n]) for r,n in zip(data,sizes,strict=True)]
    validate(banks)
    return banks
