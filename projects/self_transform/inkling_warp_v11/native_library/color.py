"""Exhaust all small grids, all output tables and all additive residues."""
from itertools import product,permutations
import json

def neighbors(m):
    return [[3*u+v for u,v in [(x,y),(x-1,y),(x+1,y),(x,y-1),(x,y+1)] if
             0<=u<m and 0<=v<3] for x in range(m) for y in range(3)]

def phase(m):
    return tuple(1+(-1)**x*(y-1) for x in range(m) for y in range(3))
def test(m):
    edges=neighbors(m)
    def full(c,n):return all(len({c[a] for a in e})==n for e in edges)
    groups=[]
    for n in [2,3]:
        all_solutions={c for c in product(range(n),repeat=3*m) if full(c,n)}
        # Fix u(0)=0 by subtracting any constant u(0) and adding it to v.
        sums={tuple((x+y)%n for x in (0,)+u for y in v) for u in product(range(n),repeat=m-1)
              for v in product(range(n),repeat=3)}
        good=sums & all_solutions
        if n==3:
            a=phase(m)
            orbit={a}
            if m==3:orbit.add(tuple(a[3*i+j] for j in range(3) for i in range(3)))
            patterns={tuple(p[t] for t in seq) for seq in orbit for p in permutations(range(n))}
            assert all_solutions==patterns and len(patterns)==(6 if m==2 else 12) and not good
            for x in range(m):
                for y in range(3):
                    for k in range(3):
                        if k==a[3*x+y]:continue
                        if y==1 or k==1:
                            d=(k-a[3*x+y])*(-1)**x
                            i=3*x+y+d
                        else:i=3*(1 if x!=1 else 0)+y
                        assert i in edges[3*x+y] and a[i]==k
        else:assert good
        groups.append(dict(colors=n,assignments=n**(3*m),full=len(all_solutions),sums=len(sums),
                full_sums=len(good),minimum_choices=min(map(len,edges))))
    return dict(shape=[m,3],phase=phase(m),labels=groups)
if __name__=='__main__':
    print(json.dumps([test(m) for m in [2,3]],indent=2,sort_keys=True))
