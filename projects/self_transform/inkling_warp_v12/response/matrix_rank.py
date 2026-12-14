"""A finite-rank witness for the realized image of a paired program."""
from __future__ import annotations
import hashlib
import numpy as np

P=65521
ORDER=128


def need(ok,why):
    if not ok:raise ValueError(why)


def pivot(codes):
    """Return a minor with independent rows and columns, in pivot order."""
    a=np.asarray(codes)
    need(a.ndim==2 and max(a.shape)<=ORDER and a.dtype.kind in 'iu','integral inputs')
    a=a.astype(np.int64)%P
    n,m=a.shape
    rows=np.arange(n)
    cols=[]
    det=1
    for j in range(m):
        k=len(cols)
        pos=np.flatnonzero(a[k:,j])
        if len(pos)==0:continue
        p=k+int(pos[0])
        if p!=k:
            rows[[k,p]]=rows[[p,k]]
            a[[k,p]]=a[[p,k]]
        cols.append(j)
        v=int(a[k,j])
        det=det*v%P
        # A row exchange among unused rows fixes the order of the witness,
        # including which original row will be chosen next.
        t=(a[k+1:,j]*pow(v,-1,P))%P
        a[k+1:,j:]=(a[k+1:,j:]-t[:,None]*a[k,j:])%P
        if len(cols)==n:break
    sel=rows[:len(cols)].tolist()
    chosen=codes[np.ix_(sel,cols)]
    rank=len(cols)
    digest=hashlib.sha256(np.asarray(chosen.astype(np.int64)%P,dtype='<u2').tobytes()).hexdigest()
    return dict(rows=sel,columns=cols,rank=rank,modulus=P,det=det,residue_sha=digest)


def image(before,after):
    """All changes must be integral in grid units. Streaming memory is offline only."""
    need(before.shape==after.shape==(2304,3072),'size')
    changes=np.empty(before.shape,np.int32)
    for i in range(0,len(after),32):
        parts=slice(i,i+32)
        diff=(after[parts].astype(np.float64)-before[parts])*8388608
        need(np.isfinite(diff).all() and np.max(np.abs(diff))<2**25,'bound')
        changes[parts]=diff
        need(np.all(changes[parts]==diff),'off-grid displacement')
    return changes


def spectrum(w):
    """Best relative squared errors before prediction. A zero change has no tail."""
    k=(1,2,4,8,16)
    x=w.astype(np.float64,copy=False)
    need(x.ndim==2 and min(x.shape)>=16 and np.isfinite(x).all(),'matrix')
    g=x@x.T if x.shape[0]<=x.shape[1] else x.T@x
    z=np.linalg.eigvalsh(g)[::-1]
    norm2=float(g.trace())
    need(abs(float(z.sum())-norm2)<=1e-9*max(1,norm2),'energy')
    need(z[-1]>=-1e-10*max(1,norm2),'eigenvalue')
    tails=[max(0.,1.-float(z[:i].sum())/norm2) if norm2 else 0. for i in k]
    return dict(energy=norm2,stable=float(norm2/z[0]) if norm2 else 0.,
                ranks=k,tail=tails,over_1pct=[v>.01 for v in tails])
