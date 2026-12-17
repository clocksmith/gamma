"""Full correction weights and students. Only teach() receives task labels."""
from dataclasses import dataclass
import numpy as np
from rows import D, BLOCK, floats, words, shift, check, encoding, NATIVE, EXTERNAL


def head(x,scale):
    x=x.astype('f8')
    check(x.shape[-1]==D)
    return x * scale / np.sqrt(np.mean(x*x,axis=-1,keepdims=True)+1e-6)


def capped(x):
    return 30*np.tanh(x/30)


@dataclass(frozen=True)
class Full:
    row: np.ndarray
    delta: np.ndarray
    count:int
    iterations:int
    active:int
    energy:float


def teach(X,labels,yes,no):
    # Dual coordinate minimization of squared hinge with an L2 movement penalty.
    check(0<len(labels)<=16 and X.shape==(len(labels),D) and set(labels)<=set('01'))
    Y=np.array([1. if y=='1' else -1. for y in labels])
    T=Y[:,None]*X
    w0=floats(yes).astype('f8')
    margin=8.-T@(w0-floats(no))
    K=T@T.T
    K+=.05*np.diag(K).mean()*np.eye(len(labels))
    a=np.zeros(len(Y))
    diag=np.diag(K)
    for k in range(2048):
        for i in range(len(a)):
            a[i]=max(0.,a[i]+(margin[i]-K[i]@a)/diag[i])
        if np.max(np.abs(np.maximum(0.,a+(margin-K@a)/diag)-a))<1e-12:break
    else:raise ValueError('Teacher solver did not converge')
    # Each observed teaching example can only move one output row. Sum before rounding.
    delta=a@T
    check(np.allclose((a[:,None]*T).sum(axis=0),delta,atol=1.e-12,rtol=1.e-12))
    return Full(words(w0+delta),delta,len(labels),k+1,int((a>0).sum()),float(delta@delta))


def grid(yes,teacher,bits,kind):
    check(bits in (4,8) and kind in (NATIVE,EXTERNAL))
    maxcode=2**(bits-1)-1
    src=floats(yes).astype('f8')
    actual=floats(teacher).astype('f8')-src
    peak=np.abs(actual).reshape(-1,BLOCK).max(axis=1)
    exponent=np.ceil(np.log2(np.maximum(peak/maxcode,2.**-60))).astype('i2')
    check(exponent.min()>=-60 and exponent.max()<=10)
    choices=np.arange(-maxcode,maxcode+1,dtype='i2')
    quantum=np.ldexp(choices[None,:].astype('f4'),exponent.repeat(BLOCK)[:,None])
    if kind==NATIVE:
        installed=shift(yes[:,None],quantum,1)
        safe=shift(installed,quantum,-1)==yes[:,None]
        change=floats(installed).astype('f8')-src[:,None]
    else:
        safe=np.ones(quantum.shape,dtype=bool)
        change=(src[:,None].astype('f4')+quantum).astype('f8')-src[:,None]
    error=change-actual[:,None]
    check(safe[:,maxcode].all())
    return exponent,choices,error,safe


def distill(X,yes,teacher,bits,kind):
    """Minimize ||X (student - teacher)||^2 with fixed quadratic regularizer. No labels."""
    check(X.shape[1]==D and X.dtype=='f8')
    exponent,choices,error,safe=grid(yes,teacher,bits,kind)
    ints=np.where(safe,error*error,np.inf).argmin(axis=1)
    near=encoding(exponent,choices[ints],bits)
    T=X.T.copy()
    diag=np.sum(T*T,axis=1)
    penalty=.05*diag.mean()
    col=diag+penalty
    e=error[np.arange(D),ints]
    residual=X@e
    def measure():
        return [float(residual@residual),float(e@e),float(residual@residual+penalty*(e@e))]
    path=[measure()]
    changed=[]
    for _ in range(2):
        n=0
        for j in range(D):
            # Try all permitted representable values. Retain the old one on an objective tie.
            x=T[j]
            slope=x@residual - diag[j]*e[j]
            options=error[j]
            cost=options*(col[j]*options + 2.*slope)
            cost[~safe[j]]=np.inf
            where=cost.argmin()
            if cost[where]<cost[ints[j]]:
                residual+=(options[where]-e[j])*x
                ints[j]=where
                e[j]=options[where]
                n+=1
        check(np.allclose(residual,X@e,atol=2.e-10))
        path.append(measure());changed.append(n)
        check(path[-1][2]<=path[-2][2]+1.e-11)
    refined=encoding(exponent,choices[ints],bits)
    return near,refined,dict(trace=path,steps=changed,allowed=int(safe.sum()),possible=safe.size)
