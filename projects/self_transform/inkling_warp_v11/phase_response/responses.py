"""Right metric W = I + Y.T Y, implemented only through skinny matrices."""
import math,time
import numpy as np
import fit_budget as ft
from functions import SITES,MODES,HEAD,INDEX,GAIN,transform,heads

def norm2(x):
    return float(np.vdot(x,x))

def target_basis(u,v,x):
    """Obtain orthogonal left factors of T based on the measured input metric."""
    fx=v@x.T
    rho=float(((u.T@u)*(v@v.T)).sum()/((u.T@u)*(fx@fx.T)).sum())
    if not np.isfinite(rho) or rho<=0:raise ValueError('unobservable target')
    y=x*np.sqrt(rho)
    q,r=np.linalg.qr(u,mode='reduced')
    g=v@y.T
    gram=r@(v@v.T+g@g.T)@r.T
    lam,p=np.linalg.eigh((gram+gram.T)/2)
    p=p[:,::-1]
    left=q@p
    right=(p.T@r)@v
    scale=np.sqrt(np.linalg.norm(right,axis=1))
    if not (scale>0).all():raise ValueError('deficient factorization')
    return np.ascontiguousarray(left*scale),np.ascontiguousarray(right/scale[:,None]),y,rho

def best_rates(u,v,y,choices):
    """SVD terms are orthogonal on the left. This initialization ignores quantizer cross terms."""
    bank=[]
    gains=[]
    for (left,right),a,b in zip(choices,u.T,v):
        aa=[]
        bb=[]
        by=b@y.T
        for ca,cb in zip(ft.menu(left,'phase'),ft.menu(right,'phase')):
            va,vb=ca.value(),cb.value()
            py=vb@y.T
            bb.append(float(2.*(a@va)*(b@vb+by@py)-(va@va)*(vb@vb+py@py)))
            aa.append((ca,cb))
        bank.append(aa)
        gains.append(bb)
    result={}
    for budget in (31,32):
        score,split=ft.allocate(gains,budget)
        result[budget]=([opts[rate-1] for rate,opts in zip(split,bank) if rate],
                        dict(rates=list(split),additive_gain=score))
    return result

def loss(u,v,y,a,b):
    return ft.errsq(u,v,a,b)+ft.errsq(u,v@y.T,a,b@y.T)

def solvers(y):
    # Solve 128 by 128 systems using the 16 or 48 active directions.
    eye=np.eye(y.shape[0])
    return [(x,np.linalg.solve(eye+x@x.T,x)) for x in np.split(y,24,axis=1)]

def block(z,raw,rem,x,pinv,mode,tab,scale,cur_ids,cur_key):
    """Minimise ||candidate-z||² + ||rem + X(candidate-z)||² on finite candidates."""
    # rem excludes the current head. pinv = (I + XX')^{-1} X.
    wish=z-rem@pinv
    transforms=INDEX if mode in HEAD else INDEX[:1]
    gains=GAIN if mode in HEAD else GAIN[:1]
    n=128//tab.shape[1]
    # Both the ordinary target and its correlated block best response get a proposal.
    aims=np.repeat(np.stack([z,wish]),len(transforms),axis=0)
    which=np.tile(transforms,2)
    proposals=transform(mode,aims/scale,which,True)
    ids=ft.nearest(proposals.ravel(),tab,1.).reshape(-1,n)
    decoded=tab[ids].reshape(-1,128)
    choice=transform(mode,decoded,which)*scale
    # Reuse the existing symbols and shape as a third option, even if the nearest alphabet changed.
    hold=transform(mode,tab[cur_ids].reshape(1,128),int(cur_key)&15)*scale
    candidates=np.concatenate([choice,hold],axis=0)
    projected=candidates@x.T
    h=rem-x@z
    linear=projected@h-candidates@z
    quadratic=(candidates*candidates).sum(axis=1)+(projected*projected).sum(axis=1)
    costs=quadratic[:,None]*np.square(gains)[None,:]+(2.*linear)[:,None]*gains[None,:]
    pos,scale_idx=divmod(int(costs.argmin()),len(gains))
    before=(raw-z)
    old=norm2(before)+norm2(rem+x@before)
    new=candidates[pos]*gains[scale_idx]
    after=new-z
    if norm2(after)+norm2(rem+x@after)>=old:return raw,cur_ids,cur_key
    if pos==len(choice):which_id,best_ids=int(cur_key)&15,cur_ids
    else:which_id,best_ids=int(which[pos]),ids[pos]
    return new,best_ids,(scale_idx<<4)|which_id

def update_right(z,b,part,keys,ops,y,mode):
    # Keep the alphabet and global scale fixed for fair, exactly equal block budgets.
    tab=ft.table(part.bits,part.alphabet)
    ids=part.ids.copy().reshape(24,-1)
    keys=keys.copy()
    v=b.copy()
    r=y@(v-z)
    for j,(x,pinv) in enumerate(ops):
        sl=slice(128*j,128*(j+1))
        rem=r-x@(v[sl]-z[sl])
        new,ids[j],keys[j]=block(z[sl],v[sl],rem,x,pinv,mode,tab,part.scale,ids[j],keys[j])
        v[sl]=new
        r=rem+x@(v[sl]-z[sl])
    return v,ft.Code(part.bits,part.alphabet,part.scale,ids.ravel()),keys

def fit(u,v,y,ops,init,mode):
    budget=31 if mode in HEAD else 32
    pairs,meta=init[budget]
    pairs=pairs.copy()
    a,b=ft.factors(pairs)
    keys=np.zeros((len(pairs),24),dtype='u1')
    trace=[loss(u,v,y,a,b)]
    for _ in range(3):
        for i,(left,right) in enumerate(pairs):
            wb=b[i]+(b[i]@y.T)@y
            target=a[:,i]+(u@(v@wb)-a@(b@wb))/(b[i]@wb)
            cand=ft.fit_vector(target,left.bits,'phase')
            if ft.sse(target,cand.value())<ft.sse(target,a[:,i]):
                left=cand
                a[:,i]=left.value()
            z=b[i]+((a[:,i]@u)@v-(a[:,i]@a)@b)/norm2(a[:,i])
            b[i],right,keys[i]=update_right(z,b[i],right,keys[i],ops,y,mode)
            pairs[i]=(left,right)
        trace.append(loss(u,v,y,a,b))
        if trace[-1]>trace[-2]+max(1.e-15,trace[0]*1.e-11):raise ValueError('nondecreasing update')
    # Check independent full decoding, including corrections with key zero.
    for i,(_,right) in enumerate(pairs):
        decoded=heads(mode,ft.table(right.bits,right.alphabet)[right.ids],keys[i])*right.scale
        np.testing.assert_allclose(b[i],decoded,atol=1.e-17,rtol=1.e-12)
    return pairs,keys,dict(**meta,loss=trace,changed_shapes=int((keys%16!=0).sum()),
                           changed_amplitudes=int((keys//16!=0).sum()),blocks=keys.size)
