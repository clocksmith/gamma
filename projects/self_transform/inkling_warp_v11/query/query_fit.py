"""Angle and low-rank fitting. All solutions start at zero physical movement."""
import math
import numpy as np
import torch as t
import fit_step as local
import qr
from qr import require

ANGLE=2*math.atan(1/16)

def angular_jacobian(projected,g):
    a,b=projected.double().reshape(*g.shape[:2],-1,2).unbind(-1)
    c,d=g.double().reshape(*g.shape[:2],-1,2).unbind(-1)
    return (a*d-b*c).sum(1)

def angles(z,gold,projected,g,current):
    j=angular_jacobian(projected,g)
    gram=j@j.T
    ridge=float(gram.diagonal().mean())*.001
    require(ridge>0 and math.isfinite(ridge),'singular angles')
    s=t.linalg.solve(gram+ridge*t.eye(len(z),dtype=gram.dtype),2*gold.double()-z.double())
    updated=(current.double()+.5*(j.T@s)).clamp(-ANGLE,ANGLE).float()
    proposal=z.double()+j@(updated-current).double()
    return updated,dict(predicted=local.losses(proposal,gold)['cost'],damping=ridge,
                        capped=int((updated.abs()>=ANGLE).sum()))

def seed(g):
    _,s,v=t.linalg.svd(g.reshape(-1,g.shape[-1]).double(),full_matrices=False)
    require(s[3]>0,'rank-four initialization')
    return t.zeros(4,qr.WIDTH),v[:4].T.float().contiguous()

def table(live,inputs,g):
    """Enumerate exact signed alternatives at the clean Q16 base, in row tiles."""
    require(live.current is None and live.hashes()==(live.base,live.compute),'unrestored query')
    n,steps,h=g.shape
    require(h==qr.OUTPUT and inputs.shape==(n,steps,qr.WIDTH),'disagreeing dimensions')
    columns=t.empty(n,qr.PAIRS,3,dtype=t.float64)
    columns[:,:,0]=0.
    x=inputs.double().flatten(0,1)
    for i,j in qr.tiles():
        src=live.q[i:j]
        z=g[:,:,i*2:j*2].double()
        for k,instruction in enumerate((-1,1),start=1):
            candidate,lo,hi=qr.step(src,t.full((j-i,),instruction))
            require(lo>=-32768 and hi<=32767,'infeasible action')
            delta=(candidate-src.int()).double()*live.scale[i:j]
            proj=x@delta.flatten(0,1).T
            columns[:,i:j,k]=(proj.reshape_as(z)*z).reshape(n,steps,j-i,2).sum((1,3))
    return columns

def sweep(z,y,table,previous,step):
    """One exact coordinate descent sweep in the local three-way score model."""
    a=table.double().numpy().transpose(1,2,0).copy()
    m=z.double().numpy()
    target=2*y.double().numpy()
    n=len(a)
    columns=np.arange(n)
    require(a.shape==(n,3,len(m)) and m.shape==target.shape and np.isfinite(a).all(),'shape')
    c=previous.copy()
    require(c.shape==(n,) and c.min()>=0 and c.max()<=2,'prior signs')
    base=m-a[columns,c].sum(0)
    error=m-target
    initial=float(error@error)
    updates=0
    for index in (columns+97*step)%n:
        start=c[index]
        options=error+(a[index]-a[index,start])
        cost=np.einsum('ij,ij->i',options,options)
        best=int(cost.argmin())
        if cost[best]<cost[start]:
            c[index]=best
            error=options[best]
            updates+=1
    estimate=base+a[columns,c].sum(0)
    require(float(error@error)<=initial+max(1,initial)*1e-9,'local increase')
    require(np.allclose(estimate-target,error,atol=1e-9,rtol=1e-9),'sweep bookkeeping')
    return c,dict(predicted=local.losses(t.from_numpy(estimate),y)['cost'],coordinates=updates)
