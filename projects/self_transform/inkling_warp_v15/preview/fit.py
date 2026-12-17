"""Small standalone binary readers. Fitting accepts examples and support states only."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import numpy as np

ROOT=Path(__file__).resolve().parent
D=2304
DEPTH=('prelude','one','two','three','coda','depth')
MODES=DEPTH+('mean','concat','difference')
LAMBDA=(.001,.03,.3,3.,30.)
CHECKS=('supported','responsive','disclosed','completed')
MODEL=bytes.fromhex('ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17')


def split(names):
    return np.asarray([sorted(set(names),key=lambda s:sha256(s.encode()).hexdigest()).index(k)%8 for k in names])


def unit(raw):
    x=np.frombuffer(raw,'<f4').reshape(-1,6,D).astype('float64')
    n=np.linalg.norm(x,axis=2,keepdims=True)
    assert np.isfinite(n).all() and n.min()>0
    return x/n


def transform(u,mode):
    if mode in DEPTH:return u[:,DEPTH.index(mode)]
    if mode=='mean':return u.mean(axis=1)
    if mode=='concat':return u.reshape(len(u),-1)
    assert mode=='difference'
    return np.concatenate((u[:,:1],np.diff(u,axis=1)),axis=1).reshape(len(u),-1)


def estimate(x,y):
    # Columns of y are solved independently. Factorize the common Gram matrix just once.
    mean=x.mean(axis=0)
    z=x-mean
    gram=z@z.T
    penalty=np.trace(gram)/len(x)
    eigen,v=np.linalg.eigh(gram)
    assert penalty>0 and eigen.min()>-1e-8
    center=y.mean(axis=0)
    rhs=v.T@(y-center)
    dual=v@np.column_stack([rhs/(eigen+r*penalty)[:,None] for r in LAMBDA])
    w=(dual.T@z).reshape(len(LAMBDA),4,-1,D)
    scale=(np.max(np.abs(w),axis=-1)/127).astype('<f4')
    scale[scale==0]=1
    q=np.clip(np.rint(w/scale[...,None]),-127,127).astype('i1')
    rounded=(q.astype(float)*scale[...,None]).reshape(len(LAMBDA),4,-1)
    bias=(center-rounded@mean).astype('<f4')
    return q,scale,bias,rounded


def serialize(spec,j,mode,rate,model=MODEL):
    q,scale,bias,_=spec
    width=scale.shape[-1]
    header=struct.pack('<4s4Bf',b'RVP1',j,MODES.index(mode),width,rate,bias[rate,j])
    source=sha256((ROOT/'examples.json').read_bytes()).digest()
    packet=header+model+source+scale[rate,j].tobytes()+q[rate,j].tobytes()
    assert len(packet)+32<=16384
    return packet+sha256(packet).digest()


def evaluate(probs,labels):
    return (int(np.sum((probs>=0)!=(labels>0))),float(((probs-labels)**2).mean()))


def fit(raw):
    examples=json.loads((ROOT/'examples.json').read_bytes())
    y=np.array([[2*int(c)-1 for c in e['labels']] for e in examples])
    groups=split([e['group'] for e in examples])
    u=unit(raw)
    assert len(examples)==len(u)==128 and len(set(groups))==8
    result={}
    for mode in MODES:
        x=transform(u,mode)
        oof=np.zeros((len(x),len(LAMBDA),4))
        for i in range(8):
            val=groups==i
            _,_,bias,w=estimate(x[~val],y[~val])
            oof[val]=np.einsum('jkp,np->njk',w,x[val])+bias
        final=estimate(x,y)
        for j,name in enumerate(CHECKS):
            idx=min(range(len(LAMBDA)),key=lambda k:evaluate(oof[:,k,j],y[:,j]))
            pred=oof[:,idx,j]
            result[mode,name]=dict(packet=serialize(final,j,mode,idx),oof=pred,
                losses=evaluate(pred,y[:,j]),rate=LAMBDA[idx])
    for name in CHECKS:
        src=min(DEPTH,key=lambda k:result[k,name]['losses'])
        result['selected',name]=result[src,name]
    return result
