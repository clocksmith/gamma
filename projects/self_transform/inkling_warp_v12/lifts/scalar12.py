"""Slow independent path over decoded components. No compiled table or C code."""
from math import pi,sin,copysign,isfinite
from fractions import Fraction
import numpy as np

cycle=[round(sin(j*pi/512)*16384) for j in range(1024)]


def rounded(a,b=16384):
    q,r=divmod(abs(int(a)),int(b))
    return (q+int(2*r>=b))*(-1 if a<0 else 1)


def integer(x):
    value=float(x)
    if not isfinite(value):raise OverflowError
    if value==0 and copysign(1.,value)<0:return
    u=value*8388608
    return int(u) if u.is_integer() and -16777216<u<16777216 else None


def pair(x,y,f,gain,mode,invert):
    xi,yi=integer(x),integer(y)
    if xi is None or yi is None:return x,y
    t,g,h,r,s=map(int,f)
    if mode==4:
        a,b,c=t*16,g*16,h*16
    elif mode in (1,3):
        a=c=t*16
        val=Fraction(a,16384)
        coeff=2*val/(1+val**2)
        b=rounded(16384*coeff.numerator,coeff.denominator)
    else:
        a=b=c=0
    A=-1 if invert else 1
    if invert:
        xi-=gain*r;yi-=gain*s
    ops=[(0,lambda w:-rounded(w*a)),(1,lambda w:rounded(w*b)),(0,lambda w:-rounded(w*c))]
    if mode in (2,3):
        ops.extend([(0,lambda w:rounded(g*cycle[((w+512)//1024)%1024],64)),
                    (1,lambda w:rounded(h*cycle[((w+512)//1024)%1024],64))])
    for target,offset in (ops[::-1] if invert else ops):
        if target==0:xi+=A*offset(yi)
        else:yi+=A*offset(xi)
    if not invert:
        xi+=gain*r;yi+=gain*s
    if max(abs(xi),abs(yi))>=16777216:raise OverflowError
    return (xi/8388608,yi/8388608)


def reference(weights,step,invert):
    src=weights.T if step.site>=32 else weights
    vec=np.frombuffer(step.rows,'i1')
    f=np.frombuffer(step.factors,'i1').reshape(-1,5)
    n=(1,64,128)[step.axis]
    for r,a in enumerate(src):
        u=int(vec[r*len(vec)//2304])*2**step.shift
        j=0
        for b in range(0,3072,2*n):
            for d in range(n):
                z=b+d
                a[z],a[z+n]=pair(a[z],a[z+n],f[j*len(f)//1536],u,step.mode,invert)
                j+=1
