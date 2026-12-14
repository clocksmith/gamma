"""Integer lower and upper bounds. Input is a deployed Q16 grid and a direct Q16 merge."""
import math
import numpy as np

C=1<<10
H=2304
W=3072
LIMITS=dict(ideal=0,lift=7*C//4,q14=25*C//8,four=4*25*C//8)
def need(ok,msg):
    if not ok:raise ValueError(msg)

def measure(q):
    need(q.dtype==np.int16 and q.ndim==2 and q.shape[1]%128==0 and q.shape[1]<=W,'pair grid')
    v=q.astype(np.int64)
    sq=(v[:,::2]**2+v[:,1::2]**2)*(C*C)
    root=np.sqrt(sq.astype(np.float64)).astype(np.int64)
    need((root*root<=sq).all() and ((root+1)**2>sq).all(),'floor square root')
    return sq,root

def ceildiv(x,d):
    return -((-x)//d)

def head_bound(x,d,u):
    # x is the squared change lower bound, d the exact starting energy.
    # u is an upper bound on the absolute cross term, in the same units.
    if d==0:return x
    return max(0,x-ceildiv(u*u,d))

def gains(q2,r,z,lo):
    def groups(x):
        return x.reshape(len(x),-1,64).sum(axis=2)
    u=abs(groups(r*z))+groups(r+abs(z)+1)
    f=groups(lo)
    d=groups(q2)
    b=[head_bound(*row) for row in zip(f.ravel().tolist(),d.ravel().tolist(),u.ravel().tolist(),strict=True)]
    adjust=math.isqrt(32*C*C-1)+1
    g=[max(0,math.isqrt(v)-adjust)**2 for v in b]
    return [np.asarray(x,dtype=np.int64).reshape(f.shape).sum(1) for x in (b,g)]

def bounds(q,p):
    need(q.shape==p.shape,'target dimensions')
    q2,r=measure(q)
    _,t=measure(p)
    z=t-r
    lo=abs(z)-1
    sums={k:(np.maximum(0,lo-budget)**2).sum(1) for k,budget in LIMITS.items()}
    sums['upper']=((abs(z)+1)**2).sum(1)
    sums['gain'],sums['rounded_gain']=gains(q2,r,z,np.maximum(0,lo)**2)
    need((sums['upper']>=sums['ideal']).all() and (sums['ideal']>=sums['gain']).all(),'bound order')
    return sums

def grid_scale(s):
    need(s.ndim==2 and s.shape[1]==1 and s.dtype==np.float32 and np.isfinite(s).all()
         and s.min()>0,'row steps')
    ratios=[float(v).as_integer_ratio() for v in s[:,0]]
    d=max(y for _,y in ratios)
    need(all(d%y==0 for _,y in ratios),'common exponent')
    return [(x*(d//y))**2 for x,y in ratios],2*((d*C).bit_length()-1)

def sum_exact(scale,ss):
    return sum(u*v for u,v in zip(scale,ss.tolist(),strict=True))

def sse(scale,q,p):
    need(q.shape==p.shape and q.dtype==p.dtype==np.int16 and q.shape[1]<=W,'integer fields')
    # A difference of two int16 elements fits int32, but its square may not.
    return sum_exact(scale,((q.astype(np.int64)-p)**2).sum(1))*C*C

def full(q,p,s):
    need(q.shape==p.shape and q.shape[0]==len(s),'target shape')
    scale,bits=grid_scale(s)
    base={k:0 for k in (*LIMITS,'upper','gain','rounded_gain')}
    for start in range(0,len(q),64):
        sl=slice(start,start+64)
        for k,v in bounds(q[sl],p[sl]).items():
            base[k]+=sum_exact(scale[sl],v)
    return dict(bits=bits,target=sse(scale,q,p),**base)
