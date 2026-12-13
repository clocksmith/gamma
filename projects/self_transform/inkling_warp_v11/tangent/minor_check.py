"""Independent rational reduction, matrix-free contraction, and minor checking."""
import math,struct
from functools import lru_cache

def check(cond,reason):
    if not cond:raise ValueError(reason)

PRIME=65521

@lru_cache(None)
def reciprocal(b):
    check(b>0 and b&(b-1)==0,'non-dyadic')
    return pow(b,PRIME-2,PRIME)

def scalar(v):
    a,b=float(v).as_integer_ratio()
    return a*reciprocal(b)%PRIME

def rebuild(keys,grads,steps,peaks,rows,cols):
    # Reconstruct just the advertised minor, without importing any field code.
    direction=[int(x)*int(y)*reciprocal(274877906944)%PRIME for x,y in zip(steps,peaks,strict=True)]
    minor=[]
    for i in rows:
        totals=[0]*len(cols)
        for g,k in zip(grads[i],keys[i],strict=True):
            a=sum(scalar(v)*d for v,d in zip(g,direction,strict=True))%PRIME
            for h,col in enumerate(cols):
                totals[h]+=scalar(k[col])*a
        minor.append([v%PRIME for v in totals])
    return minor

def determinant(square):
    """Bottom-up column elimination, including swap signs."""
    a=[list(xs) for xs in square]
    out=1
    for j in reversed(range(len(a))):
        k=next((k for k in range(j,-1,-1) if a[j][k]),None)
        if k is None:return 0
        if k!=j:
            out=-out
            for row in a:row[k],row[j]=row[j],row[k]
        pivot=a[j][j]
        out=out*pivot%PRIME
        inv=pow(pivot,-1,PRIME)
        for col in range(j):
            z=a[j][col]*inv%PRIME
            for r in range(j):
                a[r][col]=(a[r][col]-z*a[r][j])%PRIME
    return out

def audit(obj,n,w):
    p=obj['modulus']
    check(p==PRIME and all(p%i for i in range(2,math.isqrt(p)+1)),'prime')
    rank=obj['rank_lower']
    a,b=obj['rows'],obj['cols']
    check(0<=rank<=min(n,w) and len(a)==len(b)==len(set(a))==len(set(b))==rank,'rank')
    check(set(a)<=set(range(n)) and set(b)<=set(range(w)) and sorted(b)==b,'dimensions')
    buf=bytes.fromhex(obj['minor'])
    values=struct.unpack(f'<{rank*rank}H',buf)
    check(all(x<p for x in values),'noncanonical residue')
    det=determinant([values[j*rank:(j+1)*rank] for j in range(rank)])
    check(det==obj['determinant'] and det!=0,'invalid minor')
    return rank
