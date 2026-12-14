"""Closed-form query corrections. Only the input arrays and A enter these functions."""
import math
import numpy as np

CORRECTIONS=('project','short','near','turn','scaled')
MERGED=('near','turn','scaled')
METHODS=('qbase','lora','integer',*CORRECTIONS,*(a+'_q16' for a in MERGED))

def need(value,message):
    if not value:
        raise ValueError(message)

def norm(x):
    return float(np.linalg.norm(x))

def gap(x,y):
    return norm(x-y)/max(norm(x),norm(y),1.)

def rotation(x,u,v,c,s):
    """Multiply the u+iv coordinates of row vectors by c+is."""
    a,b=x@u,x@v
    return x+np.outer((c-1)*a-s*b,u)+np.outer(s*a+(c-1)*b,v)

def rotate_verify(a,b,chol):
    f=np.linalg.solve(chol,a)
    target=np.linalg.solve(chol,b)
    moved=a.copy()
    steps=[]
    for j in range(len(f)):
        u=f[j]/norm(f[j])
        r=target[j]/norm(target[j])
        c=float(np.clip(u@r,-1,1))
        v=r-c*u
        for _ in range(2):
            v-=f[:j].T@(f[:j]@v)
            v-=u*(v@u)
        s=norm(v)
        if s<1e-12:
            if c>0:
                continue
            # An antipodal row needs a half turn in an extra axis.
            prev=np.vstack([f[:j],u])
            v=np.eye(1,len(u),int(np.argmin((prev**2).sum(axis=0))))[0]
            v-=prev.T@(prev@v)
            c,s=-1.,0.
        v=v/norm(v)
        radius=math.hypot(c,s)
        c,s=c/radius,s/radius
        f=rotation(f,u,v,c,s)
        moved=rotation(moved,u,v,c,s)
        steps.append((u,v,c,s))
    err=gap(moved,b)
    for u,v,c,s in reversed(steps):
        moved=rotation(moved,u,v,c,-s)
    back=gap(moved,a)
    need(max(err,back)<1e-8,'plane realization')
    return dict(angles=[math.atan2(s,c) for _,_,c,s in steps],forward=err,reverse=back)

def basis(x):
    u,s,vt=np.linalg.svd(x.T,full_matrices=False)
    k=int(np.count_nonzero(s>s[0]*1e-12))
    return u[:,:k],s[:k],vt[:k]

def complement_frame(a,u):
    # Orthogonalize only the r rows. Some can vanish. Supply unused axes
    # explicitly instead of trusting arbitrary full-SVD null vectors.
    n,d=a.shape
    q=np.empty((d,0))
    for vec in a:
        v=vec.copy()
        for _ in range(2):
            v-=u@(u.T@v)
            v-=q@(q.T@v)
        if norm(v)>1e-12*max(1,norm(a)):
            q=np.column_stack((q,v/norm(v)))
    while q.shape[1]<n:
        z=np.column_stack((u,q))
        v=np.eye(1,d,int(np.argmin((z*z).sum(axis=1))))[0]
        for _ in range(2):
            v-=z@(z.T@v)
        need(norm(v)>1e-8,'no spare dimension')
        q=np.column_stack((q,v/norm(v)))
    return q

def corrections(a,x,h):
    a,x,h=(np.asarray(v,dtype=np.float64) for v in (a,x,h))
    r,d=a.shape
    need(all(v.ndim==2 and v.shape[1]==d and np.isfinite(v).all() for v in (a,x,h)),'shapes')
    guard,_,_=basis(h)
    project=a-(a@guard)@guard.T
    z=np.vstack((x,h))
    target=np.column_stack((a@x.T,np.zeros((r,len(h)))))
    u,s,v=basis(z)
    need(d-len(s)>=r,'complement too small')
    short=((target@v.T)/s)@u.T
    residual=a-(a@u)@u.T
    near=short+residual
    gram=a@a.T
    chol=np.linalg.cholesky(gram)
    ratio=np.linalg.svd(np.linalg.solve(chol,short),compute_uv=False)[0]
    keep=float(1/max(1.,ratio))
    remaining=gram-keep**2*(short@short.T)
    lam,evec=np.linalg.eigh(remaining)
    need(min(lam)>-1e-10*norm(gram),'infeasible gram')
    square=(evec*np.sqrt(lam.clip(min=0)))@evec.T
    q=complement_frame(residual,u)
    left,sv,right=np.linalg.svd((square@residual)@q)
    extra=square@(left@right)@q.T
    turn=keep*short+extra
    nuclear=np.linalg.svd(square@residual,compute_uv=False).sum()
    objective=float(abs(nuclear-np.sum(extra*residual))/max(1.,nuclear))
    e=gap(gram,turn@turn.T)
    need(max(objective,e)<1e-8,'polar optimum')
    logs=dict(kept=keep,ratio=float(ratio),gram=e,nuclear_gap=objective,rank=len(s),
              guard_rank=guard.shape[1],largest=float(s[0]),smallest=float(s[-1]),
              turns=rotate_verify(a,turn,chol),effects={})
    choices={'project':project,'short':short,'near':near,'turn':turn,'scaled':turn/keep}
    for name,proposal in choices.items():
        fraction=keep if name=='turn' else 1.
        fit=gap(proposal@x.T,(a@x.T)*fraction)
        factual=norm(proposal@h.T)/max(1.,norm(a@h.T))
        need(factual<1e-8 and (name=='project' or fit<1e-8),'incompatible training and guard')
        logs['effects'][name]=dict(fit=fit,protected=factual,length=norm(proposal)/norm(a),
                                    shift=norm(proposal-a)/norm(a))
    return choices,logs
