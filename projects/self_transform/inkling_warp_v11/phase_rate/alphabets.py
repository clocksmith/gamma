"""Generate full finite alphabets and independently evaluate a label at every start."""
from itertools import product,permutations
from collections import Counter
from fractions import Fraction
import json

def check(b):
    if not b:raise ValueError('finite check')

def tri(k):
    check(k in (3,6))
    n=2 if k==3 else 13
    cells=[]
    for i,suffix in enumerate(product(range(3),repeat=k-2)):
        def orbit(b):
            return [tuple((x+a)%3 for x in (0,b,*suffix)) for a in range(3)]
        if i<n:
            # Relative phase is +1 on the common columns and +2 on column two.
            cells.extend([(orbit(0)[t],orbit(1)[(t+1)%3]) for t in range(3)])
        for j in range(2 if i<n else 0,3):
            group=orbit(j)
            if k==3:cells.extend([group[:1],group[1:]])
            else:cells.append(group)
    return cells

def parity(strong):
    def shear(a):return [0,1,3,2][a] if strong else a
    return [[(a,a^b,shear(a)^c) for a in range(4)] for b,c in product(range(4),repeat=2)]

def minimum(x,c,is_binary):
    best=len(x)+1
    for y in c:
        total=0
        for i in range(len(x)):
            if is_binary and x[i]^y[i]==3:break
            total+=x[i]!=y[i]
        else:best=min(best,total)
    check(best<=len(x))
    return best

def grade(cells,k,binary):
    starts=list(product(range(4 if binary else 3),repeat=k))
    check(sorted(w for c in cells for w in c)==starts and len(cells)==2**(k*4//3))
    check(all(all(x!=y for x,y in zip(a,b)) for c in cells for a,b in permutations(c,2)))
    hist=Counter()
    costs=[]
    for x in starts:
        row=[minimum(x,c,binary) for c in cells]
        hist.update(row)
        costs.append(sum(row))
    return dict(hist=dict(hist),total=sum(costs),cases=sum(hist.values()),
                best_start=min(costs),worst_start=max(costs),per_start=len(cells),
                mean=str(Fraction(sum(costs),sum(hist.values()))))

def classes():
    # A four-word class indexed by its first letter. No equivalence reductions.
    p=range(4)
    h=Counter()
    for u in permutations(p):
        for v in permutations(p):
            c=list(zip(p,u,v))
            z=Counter(minimum(x,c,True) for x in product(p,repeat=3))
            pattern='-'.join(str(z[i]) for i in range(4))
            matching=all(a[i^3]==a[i]^3 for a in (u,v) for i in p)
            check(pattern==('4-24-24-12' if matching else '4-24-28-8'))
            h.update([pattern])
    return dict(h)

def small():
    cases={'xor':grade(parity(False),3,True),'shear':grade(parity(True),3,True),
           'three':grade(tri(3),3,False),'six':grade(tri(6),6,False)}
    check([cases[k]['mean'] for k in ('xor','shear','three')]==['27/16','13/8','233/144'])
    a=(217*Fraction(224,81)+39*Fraction(260,81))/256
    check(Fraction(cases['six']['mean'])==a)
    values=[]
    for h in range(4):
        gain=sum(max(0,sum(x)) for x in product(range(-1,2),repeat=h))
        values.append(str(Fraction(gain,3**h)))
    check(values==['0','1/3','4/9','5/9'])
    return dict(classes=classes(),saving=values,codes=cases)

if __name__=='__main__':
    print(json.dumps(small(),indent=2,sort_keys=True))
