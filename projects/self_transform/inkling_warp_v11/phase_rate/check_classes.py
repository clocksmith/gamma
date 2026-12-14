"""Second construction of the six-pair group action and all reachable syndromes."""
from itertools import combinations,product
from pathlib import Path
from collections import Counter
from fractions import Fraction
from math import comb
import json,sys
import numpy as np

def need(ok):
    if not ok:raise AssertionError('bad certificate')

def planes():
    return [list(p) for p in combinations(range(1,16),3) if p[0]^p[1]^p[2]==0]

def group_action(d):
    # Enumerate image labels by extending an independent tuple.
    b=np.zeros((1,1),dtype=np.uint8)
    for step in range(4):
        rows=[]
        for x in range(1,16):
            sub=b[(b!=x).all(1)]
            rows.append(np.concatenate([sub,sub^x],axis=1))
        b=np.concatenate(rows,axis=0)
    need(b.shape==(20160,16))
    index=np.zeros((16,16,16),np.int16)
    for i,tuple_ in enumerate(d):index[tuple(tuple_)]=i
    transformed=np.sort(b[:,d],axis=-1)
    g=index[tuple(np.moveaxis(transformed,2,0))]
    need(g.shape==(20160,35) and np.all(np.sort(g)==np.arange(35)))
    return g

def forms_in(plane):
    return [f for f in range(1,16) if all((f&x).bit_count()%2==0 for x in plane)]

def kernel(p,d,orientation):
    code=[0]*16
    for j,i in enumerate(p):
        a=forms_in(d[i])
        k,orientation=orientation%3,orientation//3
        for word in range(16):
            u,v=((word&a[h]).bit_count()%2 for h in (k,(k+1)%3))
            code[word]|=(u+2*v)<<(2*j)
    return code

def image(z,code):
    # The numerical minimum is a canonical representative of a coset.
    return np.min(np.bitwise_xor(z[:,None],np.array(code,dtype=np.int16)[None,:]),axis=1)

def all_costs(p,d,motions,prices):
    # Vary orientations by permuting the motion patterns instead of the code.
    # For output bits (u,v), the third bit is u xor v. A cycle of this
    # triple yields every choice up to bit swapping.
    c=kernel(p,d,0)
    representative=image(np.arange(4096,dtype=np.int16),c)
    unique,classes=np.unique(representative,return_inverse=True)
    need(len(unique)==256)
    classes=classes.reshape(-1).astype(np.uint16)
    steps=np.arange(729,dtype=np.int32)
    perm=np.array([[0,1,2,3],[0,3,1,2],[0,2,3,1]],dtype=np.int16)
    costs=[]
    best_hist=None
    # For a motion m in rotated coordinates, map m back by the inverse bit cycle.
    tables=[perm[steps//3**j%3] for j in range(6)]
    for sl in range(0,729,81):
        z=np.zeros((81,729),dtype=np.int16)
        for j in range(6):
            z|=tables[j][sl:sl+81,motions[:,j]]<<(2*j)
        choices=np.full((81,256),7,dtype=np.uint8)
        np.minimum.at(choices,(np.arange(81)[:,None],classes[z]),prices[None,:])
        need(choices.max()<7)
        count=choices.sum(1)
        if not costs or count.min()<min(costs):
            best_hist=np.bincount(choices[np.argmin(count)],minlength=7).tolist()
        costs.extend(count.tolist())
    return costs,best_hist

def check_orbits(path):
    d=planes();g=group_action(d)
    seen=set();rows=0;weight=0
    valid=[]
    totals=Counter()
    multiset=Counter()
    motions=np.array(list(product(range(3),repeat=6)),dtype=np.int16)
    prices=(motions!=0).sum(1).astype(np.uint8)
    primes=35**np.arange(6,dtype=np.int64)
    for row in path.read_text().splitlines():
        a=list(map(int,row.split()))
        need(len(a) in (8,10))
        p=tuple(a[:6]);size,reason=a[6:8]
        need(sorted(p)==list(p) and 0<=p[0]<=p[-1]<35)
        # Check canonical colex member and exact orbit size. Distinct canonical
        # representatives and total orbit mass prove multiset coverage.
        ids=np.sort(g[:,p],axis=1).astype(np.int64)@primes
        label=int(np.array(p)@primes)
        need(ids.min()==label and label not in seen and size==len(np.unique(ids)))
        seen.add(label);rows+=1;weight+=size
        code=kernel(p,d,0)
        if reason==-2:
            need(len(set(code))<16 and len(a)==8)
            multiset['rank']+=size
        elif reason>=0:
            need(len(set(code))==16 and len(a)==8 and reason<4096)
            need(all(any(((w^reason)>>(2*j))&3==0 for j in range(6)) for w in code))
            multiset['forbidden']+=size
        else:
            need(reason==-1 and len(set(code))==16 and len(a)==10)
            values,hist=all_costs(p,d,motions,prices)
            need(min(values)==a[8] and values.index(min(values))==a[9])
            totals.update(values)
            best_code=kernel(p,d,a[9])
            # Third check on the selected orientation, using direct word enumeration.
            allowed=motions@(4**np.arange(6,dtype=np.int16))
            best={}
            for label0,cost in zip(image(allowed,best_code),prices):
                value=int(label0)
                best[value]=min(int(cost),best.get(value,7))
            need(len(best)==256 and sum(best.values())==a[8])
            need(np.bincount(list(best.values()),minlength=7).tolist()==hist)
            valid.append(dict(planes=list(p),mass=size,orientation=a[9],movement=a[8],
                              distribution=hist,code=best_code,
                              ties=values.count(a[8])))
            multiset['valid']+=size
    need(weight==comb(40,6)==sum(multiset.values()))
    selected=min(valid,key=lambda x:(x['movement'],x['planes'],x['orientation']))
    small=json.loads(Path('small.json').read_bytes())['codes']
    ms=Fraction(small['six']['mean'])
    mb=Fraction(selected['movement'],256)
    return dict(planes=d,classes=rows,total=weight,counts=dict(multiset),
                orientations=len(valid)*729,optimal=selected,valid=valid,
                histogram=dict(totals),binary=str(mb),phase=str(ms),
                relative_gain=str(1-ms/mb),strict=ms<mb,nonlinear_bound=str(Fraction(704,256)))

if __name__=='__main__':
    print(json.dumps(check_orbits(Path(sys.argv[1])),indent=2,sort_keys=True))
