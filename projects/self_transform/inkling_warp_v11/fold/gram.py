"""Reconstruct an exact 64 by 64 Gram matrix from the pinned rows in a second pass.

No linear algebra package is needed to verify the rational certificate.
The numerical eigensolver supplies a witness only.
"""
from pathlib import Path
from math import isqrt
from fractions import Fraction
import json
import sys

N=64
Q=2**42


def integers(words):
    # If 2**e is a common scale, BF16 becomes a small integer for every entry.
    minimum=min((b&32767)//128 for row in words for b in row)
    e=max(4,134-max(minimum,1))
    def numerator(b):
        exponent,f=divmod(b&32767,128)
        value=(f+128*(exponent!=0))<<(e+max(1,exponent)-134)
        return value if b<32768 else -value
    def row(i,x):
        return [((1 if (j&i).bit_count()%2==0 else -1)<<(e-4))-numerator(b)
                for j,b in enumerate(x)]
    x=[row(i,w) for i,w in enumerate(words)]
    s=list(map(sum,zip(*x)))
    return [[N*z-total for z,total in zip(r,s,strict=True)] for r in x],(N<<e)**2


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def prod(a,b):
    return [[dot(row,col) for col in b] for row in a]


def make(weights,initial):
    import numpy as np
    from calibrate import read
    from foldcode import digest
    w=read(weights)
    if digest(w)!=initial:
        raise ValueError('base mismatch')
    X,d=integers(w.tolist())
    del w
    G=prod(X,X)
    del X
    values,vecs=np.linalg.eigh(np.array(G,dtype=float)/float(d))
    return dict(root=initial,d=d,gram=G,values=np.maximum(np.rint(Q*values[::-1]),0).astype('i8').tolist(),
                columns=np.rint(Q*vecs[:,::-1].T).astype('i8').tolist())


def sqrt_ceil(frac,bits=55):
    z=frac*(1<<(2*bits))
    a=isqrt(z.numerator//z.denominator)
    return Fraction(a+(a*a<z),1<<bits)


def cert(data,measurement):
    """Bound every eigenvalue via two exact Frobenius residuals and Weyl's inequality."""
    if data['root']!=measurement['initial']:
        raise ValueError('wrong input')
    d,G,L,U=[data[i] for i in ['d','gram','values','columns']]
    if (not isinstance(d,int) or d<1 or d.bit_count()!=1 or
            any(len(a)!=N for a in [G,U,L,*G,*U]) or
            any(type(x)!=int for x in L+[v for row in G+U for v in row])
            or L!=sorted(L,reverse=True) or L[-1]<0):
        raise ValueError('wrong matrix schema')
    if any(sum(row) for row in G) or G!=list(map(list,zip(*G))):
        raise ValueError('not a centered Gram matrix')
    orth=prod(U,U)
    o2=sum((v-int(i==j)*Q*Q)**2 for i,row in enumerate(orth) for j,v in enumerate(row))
    ut=list(map(list,zip(*U)))
    approx=prod([[u*l for u,l in zip(row,L)] for row in ut],ut)
    r2=sum((a*Q**3-b*d)**2 for left,right in zip(G,approx) for a,b in zip(left,right))
    radius=sqrt_ceil(Fraction(r2,(d*Q**3)**2))+Fraction(L[0],Q)*sqrt_ceil(Fraction(o2,Q**4))
    initial=Fraction(int(measurement['exact']['deviation_num']),64*2**34)
    rows={}
    for r in (0,1,4,8,15,16,32,48,60,61,62,63):
        tail=sum(max(Fraction(0),Fraction(v,Q)-radius) for v in L[r:])
        upper=sum(Fraction(v,Q)+radius for v in L[r:])
        z=tail*10**20/567
        lo=isqrt(z.numerator//z.denominator)
        z=upper*10**20/567
        hi=isqrt(z.numerator//z.denominator)+1
        rows[str(r)]=dict(lower=lo/1e10,upper=hi/1e10,exceeds_fold=tail>initial)
    return dict(ranks=rows,eigenvalue_uncertainty_upper=str(radius),
                penultimate_estimate_numerator=L[-2],penultimate_estimate_denominator=Q,
                residual_numerator=str(r2),orthogonality_numerator=str(o2))


if __name__=='__main__':
    study=json.loads(Path('initial.json').read_text())
    if len(sys.argv)==2 and sys.argv[1]=='--make':
        import os
        datum=make(Path(os.environ['MODEL']),study['initial'])
        print(json.dumps(datum,separators=(',',':')))
    else:
        datum=json.loads(Path('gram.json').read_text())
        print(json.dumps(cert(datum,study),indent=2,sort_keys=True))
