"""Second implementation with no call to the fit, integer determinants or Sturm.
Uses finite-field interpolation and an integer Bezoutian.
"""
from math import gcd,prod
from functools import lru_cache


def verify(ok):
    if not ok:raise ArithmeticError('integer pencil mismatch')


@lru_cache(None)
def fields():
    # Lucas-Lehmer verification, with the small exponents checked by division.
    p=[]
    for n in (127,521):
        verify(all(n%k for k in range(2,n)))
        q=2**n-1
        x=4
        for _ in range(n-2):x=(x*x-2)%q
        verify(x==0)
        p.append(q)
    return tuple(p)


def elimination(mat,field):
    n=len(mat)
    u=[[v%field for v in row] for row in mat]
    total=1
    while n:
        j=next((k for k in range(n) if u[-1][k]),None)
        if j is None:return 0
        last=u[-1]
        if j!=n-1:
            total=-total
            for r in u:r[j],r[-1]=r[-1],r[j]
        total=total*last[-1]%field
        h=pow(last[-1],-1,field)
        basis=[(c*h)%field for c in last[:-1]]
        u=[[(a-r[-1]*b)%field for a,b in zip(r,basis)] for r in u[:-1]]
        n-=1
    return total


def modular(p,q,coef):
    # These are different interpolation points to those of the writer.
    n=len(q)
    verify(len(coef)==n+1 and len(p)==n)
    primes=fields()
    for t in range(1,n+2):
        rows=[[a+t*b for a,b in zip(row,col,strict=True)] for row,col in zip(q,p,strict=True)]
        z=sum(c*(-t)**k for k,c in enumerate(coef))
        # Each determinant is bounded in magnitude by the product of row l1 norms.
        limit=prod(sum(abs(x) for x in line) for line in rows)
        verify(abs(z)<=limit and prod(primes)>2*limit)
        for prime in primes:verify(z%prime==elimination(rows,prime))


def form(f):
    n=len(f)-1
    df=[(i+1)*z for i,z in enumerate(f[1:])]+[0]
    # Split each antisymmetric numerator x^a y^b - x^b y^a for a>b.
    m=[[0]*n for _ in range(n)]
    for a in range(n+1):
        for b in range(a):
            v=f[a]*df[b]-df[a]*f[b]
            for j in range(a-b):
                m[a-j-1][b+j]+=v
    return m


def inertia(m):
    pos=neg=0
    h=[row.copy() for row in m]
    while h:
        n=len(h)
        k=next((i for i in range(n) if h[i][i]),None)
        if k is None:
            ij=next(((i,j) for i in range(n) for j in range(i) if h[i][j]),None)
            if ij is None:break
            # e_i -> e_i + e_j creates a nonzero diagonal, even in a
            # purely off-diagonal hyperbolic plane.
            k,j=ij
            h[k]=[a+b for a,b in zip(h[k],h[j])]
            for row in h:row[k]+=row[j]
        pivot=h[k][k]
        verify(pivot)
        pos+=int(pivot>0)
        neg+=int(pivot<0)
        keep=[i for i in range(n) if i!=k]
        sign=1 if pivot>0 else -1
        u=[[abs(pivot)*h[i][j]-sign*h[i][k]*h[k][j] for j in keep] for i in keep]
        d=gcd(*(v for row in u for v in row)) or 1
        h=[[v//d for v in row] for row in u]
    return pos,neg,len(h)


def count_roots(f):
    verify(all(type(k) is int for k in f))
    if not f[-1]:return ('singular',None,None)
    p,n,z=inertia(form(f))
    if z:return ('repeated',None,None)
    verify(p>=n and p+n==len(f)-1)
    return ('simple',p-n,n)


def agree(f,x):
    status,r,k=count_roots(f)
    verify((status,r,k)==(x['status'],x.get('real'),x.get('planes')))
    return k
