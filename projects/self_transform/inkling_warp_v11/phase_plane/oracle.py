"""Separate NumPy scorer. No C calls or evaluator predictions."""
import hashlib,math
import numpy as np
from radial import need,grid_scale,sse,sum_exact,C

def half(x,d):
    whole,frac=np.divmod(x,d)
    return whole+((2*frac>d)|((2*frac==d)&(x>0)))

def invalid(x):
    return ((x < -32768)|(x > 32767)).any(1)

def selected(axis,fixed):
    bases=np.arange(16)*192
    return (np.arange(len(axis))[:,None],bases+(0*axis[:,:16] if fixed else axis[:,:16]))

def rotate(src,d,axis,fixed=False,sign=1):
    need(src.shape==d.shape==(len(axis),3072) and np.abs(d.astype('i8')).max()<=65535,'inputs')
    q=src.astype('i8')
    p=selected(axis,fixed)
    m=128*axis[:,16].astype('i8')
    e=d.astype('i8')*16
    e[p]-=d[p].sum(1)[:,None]
    need((e[p].sum(1)==0).all(),'projection')
    diag=(e*q).sum(1)
    q[p]-=sign*half(diag,512*m)[:,None]
    need(np.array_equal((e*q).sum(1),diag),'outer invariant')
    bad=invalid(q)
    # Clip only rows that have already failed, to avoid using an unsafe intermediate.
    q[bad]=0
    first=q[p].sum(1)
    n=e*(64*m*first)[:,None]
    den=16384*m*m+(e**2).sum(1)
    inc=half(n,den[:,None])
    f,r=np.divmod(n[p],den[:,None])
    count=-f.sum(1)
    need((0<=count).all() and (count<16).all(),'rounding deficit')
    rank=np.argsort(np.argsort(-r,kind='stable'),kind='stable')
    inc[p]=f+(rank<count[:,None])
    q+=sign*inc
    need(np.array_equal(q[p].sum(1),first),'central invariant')
    bad|=invalid(q)
    q[bad]=0
    diag=(e*q).sum(1)
    q[p]-=sign*half(diag,512*m)[:,None]
    need(np.array_equal((e*q).sum(1),diag),'last invariant')
    bad|=invalid(q)
    q[bad]=0
    return q.astype('i2'),bad

def ref_axis(q,axis):
    p=selected(axis,False)
    m=q[p].astype('i8')
    groups=q.reshape(len(q),16,192)
    need((m>0).all() and (groups<=m[:,:,None]).all(),'positive reference')
    need(((groups<m[:,:,None])|(np.arange(192)>=axis[:,:16,None])).all(),'reference ties')
    expect=np.clip(half(m.sum(1),2048),1,128)
    need(np.array_equal(expect,axis[:,16]),'axis scale')

def normalized(q,d):
    # Real normalization followed by a single nearest rounding (diagnostic only).
    y=q.astype('i8')+d
    n=(y*y).sum(1)
    need(n.min()>0,'zero length')
    x=y*np.sqrt((q.astype('i8')**2).sum(1)/n)[:,None]
    z=np.copysign(np.floor(abs(x)+.5),x)
    bad=invalid(z)
    z[bad]=0
    return z.astype('i2'),bad

def lengths(q):
    return [math.isqrt(z<<32) for z in (q.astype('i8')**2).sum(1).tolist()]

def score(q,s,axis,kind,factors,source,field,parts):
    scale,bits=grid_scale(s)
    target=hashlib.sha256()
    deploy=hashlib.sha256()
    error=move=lo=hi=cells=total=0
    for sl in parts():
        base=q[sl]
        truth=base.astype('i8')+field(source,s,sl)
        need(not invalid(truth).any(),'target overflow')
        truth=truth.astype('i2')
        target.update(truth)
        d=field(factors,s,sl)
        if kind=='normalized':live,bad=normalized(base,d)
        elif kind in ('direct','wide'):
            live=base.astype('i8')+d
            bad=invalid(live)
            live=live.astype('i2')
        else:live,bad=rotate(base,d,axis[sl],kind=='fixed')
        if bad.any():return dict(rejected=int(sl.start+bad.argmax()))
        deploy.update(live)
        error+=sse(scale[sl],live,truth)
        move+=sse(scale[sl],live,base)
        total+=sse(scale[sl],truth,base)
        cells+=int(np.count_nonzero(live!=base))
        for r,a,b in zip(scale[sl],lengths(live),lengths(base),strict=True):
            delta=abs(a-b)
            lo+=max(0,delta-1)**2*r
            hi+=(delta+1)**2*r
    deploy.update(s)
    return dict(rejected=None,bits=bits,energy=total,target=target.hexdigest(),sha=deploy.hexdigest(),
                error=error,move=move,changed=cells,length_lo=lo*C*C,length_hi=hi*C*C,length_bits=bits+32)
