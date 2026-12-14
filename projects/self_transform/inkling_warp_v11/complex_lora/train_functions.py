"""Reverse-mode fitting of a compact translation, paired rotation and nonlinear lifts."""
import math,time
import torch as t
from complex_map import ARMS,LEARNED,check,integers,Coeff,lift

STEPS=96
SEED=327711

def svd(a,b,gain):
    qb,rb=t.linalg.qr(b.double(),mode='reduced')
    qa,ra=t.linalg.qr(a.double().T,mode='reduced')
    p,d,v=t.linalg.svd((rb@ra.T)*gain,full_matrices=False)
    return ((qb@p)*d.sqrt()).contiguous(),(d.sqrt()[:,None]*(v@qa.T)).contiguous(),d

def scale(x,b):
    # Per-component least-squares scalar with assignments updated on a symmetric grid.
    init=x.abs().amax(1)
    unit=init/(3 if b==2 else (1<<(b-1))-1)
    check(bool((unit>0).all()),'zero component')
    for _ in range(16):
        q=integers(x/unit[:,None],b)
        unit=(q*x).sum(1)/q.square().sum(1)
    return unit

def initial(arm,u,v,levels):
    r,b=ARMS[arm]
    u,v=u[:,:r].contiguous(),v[:r].contiguous()
    if b==16:
        scales=t.ones((2,r),dtype=t.float64)
    else:
        scales=t.stack((scale(u.T,b),scale(v,b)))
    return Coeff(u/scales[0],v/scales[1,:,None],scales,t.zeros(8,dtype=t.float64),levels)

def sample(h,w,k=STEPS):
    check(w%2==0 and h>=96 and w>=256,'matrix size')
    rng=t.Generator().manual_seed(SEED)
    for _ in range(k):
        rows=t.randperm(h,generator=rng)[:96]
        starts=t.randperm(w//2,generator=rng)[:128]*2
        yield rows,t.stack((starts,starts+1),1).flatten()

def fit(arm,c,q,s,target,count=STEPS):
    if arm not in LEARNED:
        return c,[]
    bits=ARMS[arm][1]
    use_fn=(arm not in ('fit4','linear','fit16'))
    a=c.u.clone().requires_grad_()
    b=c.v.clone().requires_grad_()
    fn=c.fn.clone().requires_grad_(use_fn)
    ls=c.scales.log().requires_grad_()
    opt=t.optim.Adam([dict(params=[a,b]),dict(params=[ls]),dict(params=[fn])],foreach=False)
    trajectory=[]
    with t.enable_grad():
        for i,(rows,cols) in enumerate(sample(*q.shape,count)):
            k=.1+.45*(1+math.cos(math.pi*i/count))
            for pg,lr in zip(opt.param_groups,[.07,.01,.025],strict=True):
                pg['lr']=k*lr
            opt.zero_grad(set_to_none=True)
            u=integers(a[rows],bits,True)*ls[0].exp()
            v=integers(b[:,cols],bits,True)*ls[1].exp()[:,None]
            pred=u@v
            z=q[rows[:,None],cols]
            truth=target[rows[:,None],cols]
            site=Coeff(u,v,ls.exp(),fn,c.level)
            unit=s[rows]
            out=lift(z,unit,pred,arm,site,training=True)
            error=((out-z)*unit-truth)/c.level[0]
            loss=error.square().mean()
            loss.backward()
            check(t.isfinite(loss) and all(p.grad is not None and t.isfinite(p.grad).all() for p in
                                          ([a,b,ls,fn] if use_fn else [a,b,ls])),'bad training')
            if i in (0,count//2,count-1):
                trajectory.append(dict(step=i,mse=float(loss.detach()),factor_grad=[float(p.grad.norm()) for p in (a,b,ls)],
                                       function_grad=fn.grad.tolist() if use_fn else []))
            opt.step()
            with t.no_grad():
                fn.clamp_(-4.,4.)
    return Coeff(a.detach(),b.detach(),ls.detach().exp(),fn.detach(),c.level),trajectory
