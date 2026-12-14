"""Fit shared input and output spaces without expanding either public update."""
import math,time
import numpy as np
from scipy.linalg import eig
import exact,second

WIDTH=16
UNIT=2**28
CYCLES=12


def check(x,why):
    if not x:raise ArithmeticError(why)


def norm(x):
    return float(np.linalg.norm(x))


def sq(x):return norm(x)**2


def leading(a,r):
    w,q=np.linalg.eigh(a)
    return np.ascontiguousarray(q[:,::-1][:,:r])


def largest(mats,r):
    gram=sum(z@z.T for z in mats)
    return leading(gram,r)


def lowdim(first,other):
    # X,Y in each record are normalized low-rank factors, using the
    # entire rank of the release independent of scale and ordering.
    a,b=first;c,d=other
    left=np.column_stack([a,c])
    right=np.vstack([b,d])
    x=np.linalg.qr(left,mode='r')
    y=np.linalg.qr(right.T,mode='r').T
    n=b.shape[0]
    return x[:,:n]@y[:n],x[:,n:]@y[n:]


def energy(values,r):return float(np.sum(values[:r]**2))


def gram(f,g,transpose,r):
    def direct(item):
        x,y=item
        if transpose:x,y=y.T,x.T
        # YY^T has a PSD square root. Column concatenation of X times
        # these roots has the same left Gram matrix as the full targets.
        w,u=np.linalg.eigh(y@y.T)
        check(w.min()>-1.e-10*max(w),'loss of PSD')
        return (x@u)*np.sqrt(np.maximum(w,0.))
    l=np.column_stack((direct(f),direct(g)))
    vals=np.linalg.eigvalsh(l.T@l)
    return float(vals[-r:].sum())


def reach(f,g,z,r):
    l=np.linalg.svd(np.hstack(z),compute_uv=False)
    t=np.linalg.svd(np.vstack(z),compute_uv=False)
    a,b=energy(l,r),energy(t,r)
    c,d=gram(f,g,False,r),gram(f,g,True,r)
    check(max(abs(a-c),abs(b-d))<1.e-9,'separate energy check')
    check(abs(sq(l)-2)<1.e-9 and abs(sq(t)-2)<1.e-9,'normalization')
    separate=[np.linalg.svd(m,compute_uv=False) for m in z]
    u=sum(energy(s,r) for s in separate)
    k=energy(np.sort(np.concatenate(separate))[::-1],r)
    bound=min(a,b,u)
    check(k<=bound+1.e-9,'independent allocation outside common span')
    return dict(left=a,right=b,rank=u,split=k,gram_left=c,gram_right=d,upper=bound)


def fit(z,r,right):
    x=largest(z,r)
    y=largest([m.T for m in z],r)
    hist=[]
    def score():
        value=sum(sq(x.T@m@y) for m in z)
        check(not hist or value+1.e-11>=hist[-1],'lost energy')
        hist.append(value)
    score()
    for j in range(CYCLES):
        for rev in (right,not right):
            if rev:y=largest([m.T@x for m in z],r)
            else:x=largest([m@y for m in z],r)
        score()
    cores=[x.T@m@y for m in z]
    errors=[sq(m-x@c@y.T) for m,c in zip(z,cores,strict=True)]
    check(abs(hist[-1]+sum(errors)-2)<1.e-10,'residual')
    return hist,errors,cores


def project(first,other,r=WIDTH):
    z=lowdim(first,other)
    bounds=reach(first,other,z,r)
    tries=[fit(z,r,rev) for rev in (False,True)]
    ix=int(tries[1][0][-1]>tries[0][0][-1])
    hist,errs,c=tries[ix]
    check(hist[-1]<=bounds['upper']+1.e-9,'fitted solution exceeded ceiling')
    return c,dict(**bounds,errors=errs,histories=[v[0] for v in tries],pick=ix,energy=hist[-1])


def realify(z,vec):
    # Multiplication by a+ib in the real basis (Re v, -Im v).
    n=len(z)
    block=np.zeros((n,n))
    x=[]
    for j,root in enumerate(z):
        if root.imag<0:continue
        k=len(x)
        block[k,k]=root.real
        x.append(vec[:,j].real)
        if root.imag>0:
            block[k+1,k+1]=root.real
            block[k+1,k]=root.imag
            block[k,k+1]=-root.imag
            x.append(-vec[:,j].imag)
    check(len(x)==n,'conjugate count')
    return np.column_stack(x),block


def packet(p,q,planes):
    """Fit a constrained complex multiplier and an additional real rank-one mixer."""
    z,w=eig(q,p)
    check(np.isfinite(z).all() and sum(z.imag>0)==planes,'resolved roots')
    x,j=realify(z,w)
    y=np.linalg.inv(x)
    errs=[norm((p@x)@op@y-m)/norm(m) for op,m in zip((np.eye(len(x)),j),(p,q))]
    check(np.isfinite(errs).all(),'nonfinite reconstruction')
    return x,j,z,dict(errors=errs,ok=max(errs)<1.e-8,condition=float(np.linalg.cond(x)))


def secular(p,q,x,z):
    # A real diagonal plus rank-one control. Use the same nonreal roots
    # only for compilation. No complex operation in the resulting two cores.
    n=len(z)
    for t in (.5,.25):
        a=np.tan(math.pi*((np.arange(n)+t)/n-.5))
        if np.min(np.abs(a[:,None]-z[None,:]))>1.e-12:break
    else:return dict(ok=False,reason='pole')
    u=np.empty(n)
    for i in range(n):
        b=np.delete(a,i)
        u[i]=-(np.prod(a[i]-z)/np.prod(a[i]-b)).real
    s=np.sqrt(np.abs(u))
    h=s[:,None]/(z[None,:]-a[:,None])
    w,_=realify(z,h)
    sim=x@np.linalg.inv(w)
    inv=np.linalg.inv(sim)
    m=np.diag(a)+np.outer(s,s*np.sign(u))
    error=[norm(p@sim@inv-p)/norm(p),norm(p@sim@m@inv-q)/norm(q)]
    check(np.isfinite(error).all(),'unstable control')
    return dict(ok=max(error)<1.e-8,errors=error,condition=float(np.linalg.cond(sim)))


def trial(first,other,r=WIDTH):
    tic=time.perf_counter()
    cores,out=project(first,other,r)
    ints=[np.rint(c*UNIT).astype('i8').tolist() for c in cores]
    p,q=[np.array(a,dtype='f8')/UNIT for a in ints]
    err=sum(sq(c-t) for c,t in zip(cores,(p,q)))
    check(err<=.5*(r/UNIT)**2,'rounding')
    f=exact.polynomial(*ints)
    x=exact.count(f)
    second.modular(*ints,f)
    planes=second.agree(f,x)
    rotation=alternative=dict(ok=False,reason='irregular')
    if planes is not None:
        try:
            v,blocks,z,rotation=packet(p,q,planes)
        except (ArithmeticError,np.linalg.LinAlgError,ValueError) as problem:
            rotation=dict(ok=False,reason=str(problem))
            alternative=dict(ok=False,reason='unresolved spectrum')
        else:
            try:alternative=secular(p,q,v,z)
            except (ArithmeticError,np.linalg.LinAlgError,ValueError) as problem:
                alternative=dict(ok=False,reason=str(problem))
    return dict(**out,q_sse=err,polynomial=f,roots=x,rotation=rotation,real=alternative,
                seconds=time.perf_counter()-tic)
