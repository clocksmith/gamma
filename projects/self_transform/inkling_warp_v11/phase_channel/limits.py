"""Exact lower and upper enclosures for a one-step observation bound."""
from fractions import Fraction as Q
from pathlib import Path
from functools import lru_cache
import json

N=644087808
M=8*71500900
DEN=100000

@lru_cache(None)
def log(r):
    assert r>=1
    u=(r-1)/(r+1)
    p=u
    a=0
    for j in range(120):
        a+=2*p/(2*j+1)
        p*=u*u
    b=a+2*p/(241*(1-u*u))
    return a,b


def cost(single,double):
    assert single>=0 and double>=0 and M<single+double<=N
    a,b=1,DEN-1
    while b-a>1:
        t=(a+b)//2
        # The typical occupancy of the exponentially tilted ball controls its volume.
        x=t/DEN
        import math
        w=single*x/(1+x)+double*2*x/(1+2*x)
        if single*math.log2(1+x)+double*math.log2(1+2*x)-w*math.log2(x)<M:a=t
        else:b=t
    x=Q(a,DEN)
    lo=M*log(Q(2))[0]-single*log(1+x)[1]-double*log(1+2*x)[1]
    hi=M*log(Q(2))[1]-single*log(1+x)[0]-double*log(1+2*x)[0]
    assert hi>lo>0
    l=lo/log(1/x)[1]
    h=hi/log(1/x)[0]
    mul=10**6
    assert h-l<Q(1,mul)
    return dict(positions=N,bits=M,one=single,two=double,x=[a,DEN],lower=l*mul//1,upper=-(-h*mul//1),unit=mul)


if __name__=='__main__':
    f=json.loads(Path('../phase_fourth/fourth.json').read_bytes())
    assert f['total']*8==M and f['words']==N
    print(json.dumps(dict(binary=cost(N,0),direction=cost(0,N)),indent=2))
