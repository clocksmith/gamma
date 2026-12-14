"""Direct end-to-end readout objective on a finite code alphabet. No LoRA inputs."""
from time import monotonic
import numpy as np
from foldcode import BANK,D,K,STEP
from learn import LAM

BOOK=BANK.astype(np.float64)
BLOCK=8
SHAPE=(K,D//BLOCK)


def condition(h,y,lam):
    """Calculate the full and block optima in FP64. Rows are examples."""
    if not (h.shape==(512,D) and y.shape==(512,) and
            np.array_equal(np.bincount(y,minlength=K),np.full(K,8)) and lam in LAM):
        raise ValueError('wrong fit split')
    x=h.astype(np.float64)
    penalty=lam*np.mean(np.sum((x-x.mean(axis=0))**2,axis=1))
    if not np.isfinite(penalty) or penalty<=0:
        raise ValueError('empty covariance')
    goal=np.eye(K)[y]-1./K
    primal=x.T@x
    primal.flat[::1+D]+=penalty
    dual=x@x.T
    dual.flat[::1+len(x)]+=penalty
    xsolve=np.linalg.solve(dual,x)
    ideal=goal.T@xsolve
    gain=1/np.sqrt(np.square(ideal).mean())
    target=goal*gain
    ideal*=gain
    # (X^T X + lambda I)^{-1} = (I - X^T (X X^T + lambda I)^{-1} X) / lambda
    inverse=np.eye(D)-x.T@xsolve
    inverse=(inverse+inverse.T)/ (2*penalty)
    upper=np.linalg.cholesky(inverse).T.copy()
    residual=np.max(np.abs(ideal@primal-target.T@x))
    if residual>1e-6*np.max(np.abs(target.T@x)):
        raise ArithmeticError('unstable ridge solve')
    return x,target,ideal,primal,upper,penalty


def loss(rows,x,goal,penalty):
    response=x@rows.T
    return float(np.square(response-goal).sum()+penalty*np.square(rows).sum())


def nearest(want,metric,base):
    """Nearest row in the induced eight-dimensional squared-error metric."""
    d=want-base
    product=BOOK@metric
    distance=(BOOK*product).sum(1)[None,:]-2*d@product.T
    return distance.argmin(axis=1)


def block_fit(ideal,base,upper):
    chosen=np.zeros(SHAPE,dtype='u1')
    remaining=ideal.copy()
    for i in range(0,D,BLOCK):
        g=slice(i,i+BLOCK)
        inv=np.linalg.inv(upper[g,g])
        pick=nearest(remaining[:,g],inv@inv.T,base[:,g])
        chosen[:,i//BLOCK]=pick
        whitened=(remaining[:,g]-base[:,g]-BOOK[pick])@inv
        if g.stop<D:
            remaining[:,g.stop:]-=whitened@upper[g,g.stop:]
    return chosen


def sweep(codes,base,fit,reverse):
    x,goal,ideal,hessian,upper,penalty=fit
    weights=base+BOOK[codes].reshape(K,D)
    residual=x@weights.T-goal
    changes=0
    for j in (reversed(range(D//BLOCK)) if reverse else range(D//BLOCK)):
        g=slice(j*BLOCK,(j+1)*BLOCK)
        gram=hessian[g,g]
        old=BOOK[codes[:,j]]
        # With a proposed replacement vector v, the objective changes by a
        # constant plus v G v^T + 2 v (grad/2 - current_code G)^T.
        half_grad=residual.T@x[:,g]+penalty*weights[:,g]
        values=2*(half_grad-old@gram)@BOOK.T+(BOOK@gram*BOOK).sum(axis=1)
        best=values.argmin(axis=1)
        changes+=int((best!=codes[:,j]).sum())
        delta=BOOK[best]-old
        codes[:,j]=best
        residual+=x[:,g]@delta.T
    return changes


def solve(h,y,folded,lam):
    """Z=0 in the matched external condition. The same solver and penalties apply."""
    if (folded.shape!=(K,D) or folded.dtype.kind!='i' or
            folded.min() < -32768+2*STEP or folded.max()>32767-2*STEP):
        raise ValueError('not all instructions admissible')
    start=monotonic()
    fit=condition(h,y,lam)
    x,target,ideal,_,upper,penalty=fit
    before=monotonic()
    base=folded.astype('f8')/STEP
    codes=block_fit(ideal,base,upper)
    def penalty_value():
        return loss(base+BOOK[codes].reshape(K,D),x,target,penalty)
    objective=[penalty_value()]
    changes=[]
    for reverse in (True,False):
        changes.append(sweep(codes,base,fit,reverse))
        objective.append(penalty_value())
        if objective[-1]>objective[-2]*(1.+1e-11):
            raise ArithmeticError('descent increased objective')
    if not all(np.isfinite(objective)):
        raise ArithmeticError('nonfinite fit')
    elapsed=monotonic()-start
    if elapsed>300:
        raise RuntimeError('budget exceeded')
    return codes,dict(lam=float(lam),penalty=float(penalty),goal_rms=float(np.square(target).mean()**.5),
                      ridge=float(loss(ideal,x,target,penalty)),objective=objective,changed_blocks=changes,
                      prepare_s=before-start,seconds=elapsed)
