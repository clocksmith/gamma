"""Float proposals only. The exact checker accepts or rejects every bound separately."""
from fractions import Fraction as F
import numpy as np
import math
from proof_int import group,require,witness

def float_block(block,thresholds):
    g,w,r=block
    a,b=thresholds
    # Normalize the left Gram to entries no larger than one for the numerical proposal.
    bits=(max(int(z).bit_length() for z in g.diagonal())+1)//2
    n=1<<bits
    left=g.astype(float)/float(n*n)
    vals,u=np.linalg.eigh(left)
    act=vals>max(0.,vals.max())*1.e-13
    v=u[:,act]
    d=np.sqrt(vals[act])
    lift=d[:,None]*v.T
    unlift=v/d[None,:]
    mats=[lift@(z.astype(float)*(n*n/budget))@lift.T for z,budget in ((w,a),(r,b))]
    return n,unlift,[(z+z.T)*.5 for z in mats]

def approx(data,p):
    n,unlift,(w,r)=data
    mu,u=np.linalg.eigh(p*w+(1.-p)*r)
    u=u[:,::-1]
    mu=mu[::-1].clip(min=0.)
    weight=((w@u)*u).sum(0)
    response=((r@u)*u).sum(0)
    return mu,weight,response,u

def rationalize(data,alpha):
    n,unlift,_=data
    mu,_,_,vecs=approx(data,float(alpha))
    unit=1<<56
    basis=unlift@vecs
    integers=np.frompyfunc(lambda x:int(round(x*unit)),1,1)(basis)
    return integers,unit*n,[int(round(float(x)*unit)) for x in mu],unit

def candidates(raw):
    """Choose supporting directions by the minimum rank curves on a dyadic grid."""
    q=[]
    for i in range(65):
        alpha=F(i,64)
        rows=[approx(d,float(alpha)) for d in raw]
        u,w,r=(np.concatenate([z[j] for z in rows]) for j in range(3))
        order=np.argsort(-u,kind='stable')
        def tail(z):return np.r_[np.cumsum(z[order][::-1])[::-1],0.]
        a,b,dual=tail(w),tail(r),tail(u)
        k=int((dual>1.+1.e-10).sum())
        m=int((np.maximum(a,b)>1.-1.e-10).sum())
        q.append((k,float(dual[k-1]) if k else 0.,m,max(a[m],b[m]),alpha))
    return sorted({F(0),F(1),max(q,key=lambda z:z[:2])[-1],min(q,key=lambda z:z[2:4])[-1]})

def certified(blocks,thresholds,selected=None):
    raw=[float_block(z,thresholds) for z in blocks]
    options=candidates(raw) if selected is None else selected
    bounds=[]
    for alpha in options:
        props=[rationalize(z,alpha) for z in raw]
        bounds.append(witness(blocks,thresholds,alpha,props))
    # The original public low rank factors always meet any nonnegative error tolerance.
    cap=sum(len(z[0]) for z in blocks)
    best=min((r['feasible'] for r in bounds if r['feasible'] is not None),
             key=lambda z:z['rank'],default=dict(rank=cap,allocation=[len(z[0]) for z in blocks]))
    minimum=max(r['lower'] for r in bounds)
    require(minimum<=best['rank']<=cap,'inconsistent lower/upper')
    single={('weight' if k else 'response'):next(r['lower'] for r in bounds if r['alpha']==[k,1])
            for k in (0,1)}
    return dict(lower=minimum,upper=best['rank'],fixed=minimum==best['rank'],
                excludes_32=minimum>32,achieves_32=best['rank']<=32,
                one_axis=single,allocation=best['allocation'],proofs=bounds)

def analyze(sites,method):
    base=certified(*group(sites,method))
    relaxed=certified(*group(sites,method,True))
    # A feasible REAL rank in the enlarged region is not a deployable rounding witness.
    return dict(real=base,rounding_relaxation=relaxed)
