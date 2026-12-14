"""Check the certificate by outward fixed-point rounding of another expansion."""
from pathlib import Path
import json
from itertools import product
from math import comb

P=10**36
def need(test):
    if not test:raise ValueError('certificate')
def ln(p,q):
    need(p>=q>0)
    # v=1-q/p. Maintain an interval for scaled v^k.
    x=y=P
    a=b=0
    for k in range(1,601):
        x=x*(p-q)//p
        y=(y*(p-q)+p-1)//p
        a+=x//k
        b+=(y+k-1)//k
    # Remaining terms bounded by the geometric series starting even one term early.
    b+=(y*p+q-1)//q
    return a,b

def certify(r):
    n,m=r['positions'],r['bits']
    x,d=r['x']
    s,t=r['one'],r['two']
    mul=r['unit']
    need(n==644087808 and m==71500900*8 and mul==1000000 and 0<x<d)
    need(0<=s<=s+t<=n)
    c=ln(d,x)
    f,g,h=ln(2,1),ln(d+x,d),ln(d+2*x,d)
    lo=m*f[0]-s*g[1]-t*h[1]
    hi=m*f[1]-s*g[0]-t*h[0]
    need(hi>=lo>0 and c[0]>0 and r['upper']-r['lower'] in (1,2))
    need(lo*mul>=r['lower']*c[1] and hi*mul<=r['upper']*c[0])
    return r['lower']//mul

def check_all():
    raw=json.loads(Path('limits.json').read_bytes())
    need(raw['binary']['one']==raw['direction']['two']==644087808)
    for key,r in raw.items():
        print(key,certify(r),'changes at least')
        p,q=r['x']
        # Check small exact weighted volumes against the same product.
        step=1 if key=='binary' else 2
        for n in range(1,10):
            left=sum(p**sum(x>0 for x in z)*q**sum(x==0 for x in z)
                     for z in product(range(step+1),repeat=n))
            need(left==(q+step*p)**n)
            need(left==sum(comb(n,j)*step**j*p**j*q**(n-j) for j in range(n+1)))
if __name__=='__main__':check_all()
