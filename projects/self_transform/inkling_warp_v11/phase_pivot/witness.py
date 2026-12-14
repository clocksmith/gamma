"""An independent full-field check of the decoded program, evaluated on
read-only tiles of the starting grid. The stream digest predicts all writes.
"""
import hashlib,math,time
import numpy as np


def check(ok):
    if not ok:raise ValueError('independent factor replay')


def calculate(q,s,a,b,target):
    tic=time.perf_counter()
    check(a.dtype==b.dtype==target.dtype==np.float64 and 0<len(b)<=28 and a.shape[1]==len(b))
    check(q.shape==target.shape==(len(a),b.shape[1]) and s.shape==(len(a),1))
    stamp=hashlib.sha256()
    moved=0
    floor=[]
    errors=[]
    latent=[]
    marginal=0
    remade=[]
    for k in range(0,len(q),64):
        sl=slice(k,k+64)
        den=s[sl].astype('f8')
        u=a[sl]
        y=np.einsum('ir,rj->ij',u,b,optimize=False)
        ref=target[sl]
        x=y/den
        # Rounding is away from zero at half steps. For near-ties test
        # against the declared binary64 GEMM as well as a second summation.
        mag=np.abs(x)
        ambiguous=np.abs(mag-np.trunc(mag)-.5)<=1.e-8
        near=int(np.count_nonzero(ambiguous))
        marginal+=near
        if near:
            verify=(u@b)/den
            check(np.max(abs(verify[ambiguous]-x[ambiguous]))<1.e-8)
            x[ambiguous]=verify[ambiguous]
        inside=np.abs(x)
        dec=np.trunc(inside)+(inside-np.trunc(inside)>=.5)
        z=np.where(x<0,-dec,dec).astype('<i4')
        grid=z+q[sl].astype('<i4')
        check(np.min(grid)>=-32768 and np.max(grid)<=32767)
        stamp.update(grid.astype('<i2'))
        d=z*den
        moved+=int(np.count_nonzero(z))
        errors.append(float(np.square(d-ref).sum()))
        latent.append(float(np.square(y-ref).sum()))
        remade.append(float(np.square(y-d).sum()))
        floor.append(float(np.square(ref-np.rint(ref/den)*den).sum()))
    stamp.update(s)
    return dict(rank=len(b),active=stamp.hexdigest(),sse=math.fsum(errors),words=q.size,rows=len(q),
                changed=moved,continuous=math.fsum(latent),rounding=math.fsum(remade),
                nearest=math.fsum(floor),near_ties=marginal,seconds=time.perf_counter()-tic)
