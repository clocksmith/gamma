"""Local models of all 48 scores. No validation data, autograd tapes or model calls."""
import hashlib
import math
import numpy as np
import torch as t
import pair_map as p

def seeded(n):
    return np.frombuffer(hashlib.shake_256(b'CS01/start').digest(n),'u1')&3

def losses(m,y):
    error=m.double()-2*y.double()
    bce=t.nn.functional.softplus(-m.double()*y.double())
    return dict(cost=float(.5*error.square().mean()),loss=float(bce.mean()),
                correct=int(((m>0)==(y>0)).sum()))

def contract(k,grad,u,q,units,mode):
    """N by 7 by width activations. u already includes the row scales."""
    n,steps,w=k.shape
    h=grad.shape[2]
    p.need(grad.shape==(n,steps,h) and q.shape==(h,w) and u.shape==(h,) and w%2==0,'bad derivative')
    weighted=grad.reshape(n*steps,h)*u
    a=k[:,:,0::2]
    b=k[:,:,1::2]
    if mode=='translation':
        change=weighted.sum(1).view(n,steps,1)
        x=(a*change).sum(1)
        y1=y2=(b*change).sum(1)
    else:
        p.need((h,w)==(p.H,p.W),'production matrix required')
        terms=3 if mode=='coupling' else 2
        # Generate sign tables in small tiles without keeping a clean weight matrix.
        # Contract all response gradients in one matrix product per sign dependency.
        masks=t.empty((terms,h,w//2),dtype=t.int8)
        for lo,hi in p.starts():
            signs=p.directions(mode,q,units,lo,hi)
            for j in range(terms):
                masks[j,lo:hi].copy_(signs[j])
        def column(j,z):
            return (z*(weighted@masks[j].to(k.dtype)).view_as(z)).sum(1)
        x=column(0,a)
        y1=column(1,b)
        y2=column(2,b) if terms==3 else y1
    # Codes 0 to 3 encode (--), (+-), (-+), (++).
    return t.stack((-x-y1,x-y2,-x+y1,x+y2),dim=-1)

def sweep(scores,gold,table,previous,step):
    """One cyclic discrete least-squares sweep with a recomputed 4-way response per pair."""
    z=table.detach().double().numpy().transpose(1,2,0).copy()
    m=scores.detach().double().numpy()
    y=2*gold.detach().double().numpy()
    n=len(z)
    ids=np.arange(n)
    p.need(z.shape==(n,4,len(m)) and y.shape==m.shape and np.isfinite(z).all(),'bad sweep')
    chosen=seeded(n) if previous is None else np.array(previous,copy=True)
    base=m if previous is None else m-z[ids,chosen].sum(axis=0)
    error=base+z[ids,chosen].sum(axis=0)-y
    initial=float(error@error)
    updates=0
    for j in (ids+97*step)%n:
        source=chosen[j]
        options=z[j]-z[j,source]+error
        cost=np.einsum('ij,ij->i',options,options)
        best=cost.argmin()
        if cost[best]<cost[source]:
            error=options[best]
            chosen[j]=best
            updates+=1
    pred=t.from_numpy(base+z[ids,chosen].sum(axis=0))
    assert float(error@error)<=initial+1e-9*max(initial,1.)
    return chosen,dict(predicted=losses(pred,gold)['cost'],coordinates=updates)

def seed_factors(grad,u,w,rank):
    """A is zero. B spans the translation and optional residual gradient directions."""
    h=len(u)
    p.need(rank in (1,4) and t.isfinite(u).all() and u.norm()>0,'bad continuous basis')
    if rank==1:
        return t.zeros((1,w),dtype=u.dtype),u[:,None].contiguous()
    v=u.double()/u.double().norm()
    a=grad.reshape(-1,h).double().clone()
    a-=(a@v)[:,None]*v[None,:]
    _,singular,vt=t.linalg.svd(a,full_matrices=False)
    p.need(singular[2]>0,'rank deficient derivative')
    b=t.cat([v[:,None],vt[:3].T],dim=1).contiguous()
    p.need((b.T@b-t.eye(4,dtype=b.dtype)).abs().max()<1e-6,'initial basis not orthogonal')
    return t.zeros((rank,w),dtype=u.dtype),b.to(u.dtype)

def derivatives(k,g,ab):
    a,b=ab
    ja=(g@b).transpose(1,2)@k
    jb=g.transpose(1,2)@(k@a.T)
    return ja,jb

def continuous(scores,gold,k,grad,ab):
    a,b=ab
    ja,jb=derivatives(k,grad,ab)
    fixed=a.size(0)==1
    j=ja.flatten(1) if fixed else t.cat((ja.flatten(1),jb.flatten(1)),dim=1)
    j=j.double()
    gram=j@j.T
    ridge=float(gram.diagonal().mean())*.001
    p.need(math.isfinite(ridge) and ridge>0,'zero derivative')
    residual=2*gold.double()-scores.double()
    sol=t.linalg.solve(gram+ridge*t.eye(len(gram),dtype=gram.dtype),residual)
    step=(j.T@sol)*.5
    new_a=a+step[:a.numel()].view_as(a).to(a.dtype)
    if fixed:
        # ||u a^T||_F <= ||u||_2 sqrt(width), the common physical budget.
        norm=float(new_a.double().norm())
        if norm>math.sqrt(a.size(1)):
            new_a=new_a*(math.sqrt(a.size(1))/norm)
        new_b=b
        change=(new_a-a).flatten()
    else:
        new_b=b+step[a.numel():].view_as(b).to(b.dtype)
        change=t.cat(((new_a-a).flatten(),(new_b-b).flatten()))
    p.need(t.isfinite(change).all(),'nonfinite change')
    estimate=scores.double()+j@change.double()
    return (new_a,new_b),dict(predicted=losses(estimate,gold)['cost'],damping=ridge)
