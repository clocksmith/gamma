"""Check eigen proposals by integer calculation. No floating tolerance authorizes a bound."""
from fractions import Fraction as F
from math import isqrt
import numpy as np

def require(ok,m):
    if not ok:raise ValueError(m)
def ceil_root(x):
    require(type(x) is int and x>=0,'negative radicand')
    z=isqrt(x)
    return z+int(z*z!=x)
def inner(x,y):return int((x*y.T).sum())
def enlarge(a,cap4):
    # ceil((sqrt(a)+sqrt(cap4/4))**2), rounded up in each individual term.
    return a+(cap4+3)//4+ceil_root(a*cap4)

def group(sites,arm,rounded=False):
    """Bring the four pairs of matrices to one exact weight and one exact response unit."""
    bits=[max(v['bits'][i] for v in sites) for i in (0,1)]
    sums=[0,0]
    bounds=[0,0]
    blocks=[]
    for v in sites:
        g,w,r=(np.array(v[k],dtype=object) for k in ('left','weight','response'))
        for z in (g,w,r):
            require(z.ndim==2 and z.shape[0]==z.shape[1]==len(g) and np.array_equal(z,z.T)
                    and all(type(t) is int for t in z.flat),'integer symmetric matrices')
        require([inner(g,w),inner(g,r)]==v['norms'],'target energies')
        for i,z in enumerate((w,r)):
            fac=1<<(bits[i]-v['bits'][i])
            z*=fac
            sums[i]+=fac*v['methods'][arm]['exact'][i]
            bounds[i]+=fac*v['four_bounds'][i]
        blocks.append((g,w,r))
    if rounded:sums=[enlarge(a,b) for a,b in zip(sums,bounds,strict=True)]
    require(min(sums)>0,'nonpositive threshold')
    return blocks,tuple(sums)

def verify_basis(block,thresholds,alpha,proposal):
    # Given a real (unwritten) left matrix B with Gram G, approximate
    # Z = B (p W/a + (1-p) R/b) B' by (B K) diag(mu) (B K)'.
    g,w,r=block
    a,b=thresholds
    p,m=alpha.numerator,alpha.denominator
    require(type(a) is type(b) is int and 0<=p<=m and min(a,b)>0,'bad threshold')
    h=p*b*w+(m-p)*a*r
    total=m*a*b
    ki,dk,ls,dl=proposal
    require(type(dl) is int and type(dk) is int and min(dl,dk)>0,'denominators')
    require(ki.shape==(len(g),len(ls)) and ki.dtype==object and all(type(v) is int for v in ki.flat),
            'proposal basis')
    require(all(type(x) is int and x>=0 for x in ls),'spectrum')
    denom=dk*dk
    gk=g@ki
    gram=ki.T@gk
    eps=ceil_root(int(np.square(gram-np.eye(len(ls),dtype=object)*denom).sum()))
    approx=(ki*np.array(ls,dtype=object))@ki.T
    residual=g@(h*(dl*denom)-total*approx)
    upper=F(ceil_root(inner(residual,residual)),total*dl*denom)
    # Spectral norm error in the basis Gram is bounded above by its Frobenius norm.
    # Scale the whole proposed spectrum to bound every leading partial sum from above.
    spectrum=[F((denom+eps)*x,dl*denom) for x in ls]
    captured=[]
    for z in (w,r):
        # For any subset J of columns, the orthogonal projector onto span(B K_J)
        # dominates B K_J K_J' B' / (1+eps/denom) in the PSD order.
        captured.append([F(int(x),denom+eps) for x in ((z@gk)*gk).sum(0)])
    return dict(energy=F(inner(g,h),total),spectrum=spectrum,residual=upper,orthogonal=F(eps,denom),
                target=[inner(g,w),inner(g,r)],captured=captured)

def witness(blocks,thresholds,alpha,proposals):
    """Global Ky Fan cut and a constructive upper witness using the suggested subspaces."""
    cert=[verify_basis(q,thresholds,alpha,k) for q,k in zip(blocks,proposals,strict=True)]
    t=sum(x['energy'] for x in cert)
    # Sum of residual norms also bounds the Frobenius norm of their block diagonal.
    error=sum(x['residual'] for x in cert)
    ranked=sorted(((-v,j,i) for j,z in enumerate(cert) for i,v in enumerate(z['spectrum'])))
    remaining=[F(sum(x['target'][i] for x in cert)) for i in (0,1)]
    take=[0]*len(blocks)
    lower=0
    upper=None
    last=None
    guard=None
    chosen=None
    for k in range(len(ranked)+1):
        cut=t-ceil_root(k)*error
        if cut>1:lower,last=k+1,cut
        if k==32:guard=cut
        if upper is None and all(x<=y for x,y in zip(remaining,thresholds)):
            upper=k
            chosen=dict(rank=k,allocation=take.copy(),relative=[float(x/y) for x,y in zip(remaining,thresholds)])
        if k==len(ranked):break
        negative,j,i=ranked[k]
        take[j]+=1
        t+=negative
        for d in (0,1):remaining[d]-=cert[j]['captured'][d][i]
    require(upper is None or lower<=upper,'crossed rank estimates')
    return dict(alpha=[alpha.numerator,alpha.denominator],lower=lower,
                last_exclusion=float(last) if last is not None else None,
                at_32=float(guard) if guard is not None else None,excludes_32=lower>32,
                feasible=chosen,epsilon=max(float(x['orthogonal']) for x in cert),
                remainder=float(error))
