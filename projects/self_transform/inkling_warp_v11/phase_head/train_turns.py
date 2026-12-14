"""Back-train native BF16 commands directly on real hidden states.

For an n by d block B and class row i, every conditional objective is
v M v' + 2u v' + constant. Gradients and discrete updates use the installed
activation response, including all of the data used to retain the inverse.
"""
import time
import numpy as np
from shell import need
from turns import book

PENALTIES=(.03,.3,3.,30.)


def problem(x,labels,n,lam):
    h=np.asarray(x,dtype='<f8')
    m,d=h.shape
    need(labels.shape==(m,) and np.array_equal(np.bincount(labels,minlength=n),np.full(n,m/n)))
    need(np.isfinite(h).all() and n>=2 and lam in PENALTIES)
    goal=np.eye(n)[labels]-1./n
    penalty=lam*np.mean(np.sum((h-h.mean(axis=0))**2,axis=1))
    need(np.isfinite(penalty) and penalty>0)
    xx=h.T@h
    xx.flat[::d+1]+=penalty
    g=h@h.T
    g.flat[::m+1]+=penalty
    aux=np.linalg.solve(g,h)
    ideal=goal.T@aux
    gain=1/np.sqrt(np.square(ideal).mean())
    goal*=gain;ideal*=gain
    inverse=np.eye(d)-h.T@aux
    upper=np.linalg.cholesky((inverse+inverse.T)/(2*penalty)).T.copy()
    need(np.max(np.abs(ideal@xx-goal.T@h))<=1e-6*np.max(np.abs(goal.T@h)))
    return h,goal,ideal,xx,upper,penalty


def objective(w,h,goal,penalty):
    return float(np.square(h@w.T-goal).sum()+penalty*np.square(w).sum())


def argmin(rows,metric,u):
    # Class x command x block width. The last dimension is 2 or 8.
    quad=np.einsum('nkd,nkd->nk',rows@metric,rows)
    terms=quad+2.*np.einsum('nd,nkd->nk',u,rows)
    return terms.argmin(axis=1).astype('u1')


def assemble(p,codes):
    n,width=codes.shape
    return p[np.arange(n)[:,None],np.arange(width),codes].reshape(n,-1)


def feedback(p,ideal,upper):
    n,m,k,b=p.shape
    need(ideal.shape==(n,m*b) and k<=256)
    rem=ideal.copy()
    codes=np.empty((n,m),dtype='u1')
    for j in range(m):
        g=slice(j*b,(j+1)*b)
        inv=np.linalg.inv(upper[g,g])
        metric=inv@inv.T
        act=p[:,j]
        cmd=argmin(act,metric,-rem[:,g]@metric)
        codes[:,j]=cmd
        e=(rem[:,g]-act[np.arange(n),cmd])@inv
        if j+1<m:
            rem[:,g.stop:]-=e@upper[g,g.stop:]
    return codes


def backtrain(p,codes,fit,reverse):
    h,target,_,H,_,penalty=fit
    n,m,k,b=p.shape
    w=assemble(p,codes)
    residual=h@w.T-target
    changes=0
    predicted_fall=0.
    norm2=0.
    for j in (reversed(range(m)) if reverse else range(m)):
        g=slice(j*b,(j+1)*b)
        prior=w[:,g]
        gram=H[g,g]
        half_gradient=residual.T@h[:,g]+penalty*prior
        norm2+=float(np.square(half_gradient).sum())
        u=half_gradient-prior@gram
        cmd=argmin(p[:,j],gram,u)
        changes+=int((cmd!=codes[:,j]).sum())
        delta=p[np.arange(n),j,cmd]-prior
        predicted_fall-=float(np.sum((delta@gram+2*half_gradient)*delta))
        residual+=h[:,g]@delta.T
        codes[:,j]=cmd
    return dict(changes=changes,conditional_gradient_l2=2*float(np.sqrt(norm2)),
                predicted_drop=predicted_fall)


def fit(h,labels,states,name,orbit,lam):
    start=time.monotonic()
    n=len(states)
    need(h.shape==(n*8,2304))
    problem_data=problem(h,labels,n,lam)
    x,y,ideal,H,U,pen=problem_data
    prep=time.monotonic()
    raw=book(orbit,states,name)
    need(raw.shape[:2]==(n,h.shape[1]//raw.shape[-1]))
    rms=float(np.sqrt(np.mean(np.square(raw,dtype=np.float64))))
    need(np.isfinite(rms) and rms>0)
    points=raw.astype(np.float64)/rms
    since=time.monotonic()
    codes=feedback(points,ideal,U)
    def loss():
        return objective(assemble(points,codes),x,y,pen)
    values=[loss()]
    sweeps=[]
    for reverse in (True,False):
        info=backtrain(points,codes,problem_data,reverse)
        values.append(loss())
        need(values[-1]<=values[-2]*(1+1e-11),'loss increased')
        need(abs(values[-2]-values[-1]-info['predicted_drop'])<=values[0]*1e-10,'drop mismatch')
        sweeps.append(info)
    norm2=float(np.square(ideal).sum())
    before=objective(ideal,x,y,pen)
    need(np.isfinite(values).all() and values[-1]+1e-10*values[0]>=before)
    costs=dict(candidate_view_bytes=raw.nbytes,training_table_bytes=points.nbytes,
               chol_bytes=U.nbytes,gram_bytes=H.nbytes)
    return codes,dict(rho=lam,objective=values,continuous=before,penalty=float(pen),
                      target_rms=float(np.mean(y**2)**.5),ideal_energy=norm2,normalizer=rms,
                      sweeps=sweeps,linear_s=prep-start,template_s=since-prep,
                      optimizer_s=time.monotonic()-since,workspace=costs)
