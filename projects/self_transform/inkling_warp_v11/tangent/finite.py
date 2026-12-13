"""Finite-field rank lower bounds for dyadic score derivatives. No SVD here."""
import hashlib
import math
import numpy as np

P=65521
assert all(P%k for k in range(2,math.isqrt(P)+1))
LUT=np.array([pow(2,(max(i,1)-150),P) for i in range(255)],dtype=np.int64)

def sha(x):
    return hashlib.sha256(np.ascontiguousarray(x)).hexdigest()

def field(x):
    x=np.ascontiguousarray(x)
    assert x.dtype=='<f4' and np.isfinite(x).all()
    words=x.view('<u4')
    exponent=(words>>23)&255
    m=(words&0x7fffff).astype('i8')+np.int64(exponent>0)*(1<<23)
    return (m*LUT[exponent]*np.where(words>>31,-1,1))%P

def jacobian(keys,grads,steps,peaks):
    """u = steps * peaks * 2^-38. Products stay below signed 64 bits."""
    n,t,w=keys.shape
    h=len(steps)
    assert n<=48 and t<=7 and w<=3072 and h<=2304
    assert grads.shape==(n,t,h) and len(peaks)==h
    assert np.issubdtype(steps.dtype,np.signedinteger) and np.issubdtype(peaks.dtype,np.signedinteger)
    assert (np.abs(steps.astype('i8'))<=768).all() and (peaks>=1).all()
    u=((steps.astype('i8')%P)*(peaks%P)*pow(2,-38,P))%P
    coeff=(field(grads)@u)%P
    return ((field(keys)*coeff[:,:,None]).sum(1))%P

def eliminate(mat):
    work=np.array(mat,dtype=np.int64,copy=True)%P
    n,w=work.shape
    cols=[];rows=list(range(n))
    for j in range(w):
        i=len(cols)
        if i==n:break
        hits=np.flatnonzero(work[i:,j])
        if not len(hits):continue
        k=i+int(hits[0])
        rows[i],rows[k]=rows[k],rows[i]
        work[[i,k]]=work[[k,i]]
        work[i]=(work[i]*pow(int(work[i,j]),-1,P))%P
        work[i+1:]=(work[i+1:]-work[i+1:,j:j+1]*work[i])%P
        cols.append(j)
    return rows[:len(cols)],cols

def certificate(keys,grads,steps,peaks):
    j=jacobian(keys,grads,steps,peaks)
    rows,cols=eliminate(j)
    view=j[np.ix_(rows,cols)].astype('<u2')
    # Independent ratio conversion and elimination check.
    from minor_check import rebuild,determinant
    alt=rebuild(keys,grads,steps,peaks,rows,cols)
    assert alt==view.tolist()
    det=determinant(alt)
    assert det!=0
    return dict(modulus=P,rank_lower=len(rows),rows=rows,cols=cols,determinant=det,
                matrix=sha(j.astype('<u2')),keys=sha(keys),grads=sha(grads),
                minor=view.tobytes().hex())
