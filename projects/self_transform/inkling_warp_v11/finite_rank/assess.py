"""Read saved rows as dyadics. Independently score the rounded and capped responses."""
import hashlib
import json,math,os,sys
from pathlib import Path

import numpy as np

from check_rank import BASE, SOURCE, fitting

def require(c,m):
    if not c:raise ValueError(m)

def fp32_bound(r):
    eps=2.0**-24
    return (r*eps)/(1.-r*eps)

def packet(out,name,meta,dtype='<f4'):
    raw=(out/name).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==meta['seals'][name],name)
    a=np.frombuffer(raw,dtype).astype('float64')
    require(np.isfinite(a).all(),name)
    return a

def validate_projection(raw,base,x,v,u):
    # Include independent rounded additions to allow a non-FMA implementation.
    expected=base+((x@v)@u.T)
    bound=(np.abs(base)+(np.abs(x)@np.abs(v))@np.abs(u).T)*fp32_bound(2*x.shape[1]+2*v.shape[1]+2)
    gap=np.abs(raw-expected)
    require(np.all(gap<=bound+1e-12),'stored factors drift')
    return float(gap.max())

def decisions(scores,labels):
    idx=np.arange(len(labels))
    target=scores[idx,labels]
    arr=scores.copy()
    arr[idx,labels]=-np.inf
    gap=target-arr.max(axis=1)
    pred=np.argmax(scores,axis=1)
    tied=(scores.max(axis=1)[:,None]==scores).sum(axis=1)>1
    require(np.all((gap<=0)|(pred==labels)),'winner')
    return dict(correct=int((pred==labels).sum()),strict=int((gap>0).sum()),min_gap=float(gap.min()),
                ties_at_top=int(tied.sum()),correct_class_tied=int((gap==0).sum()),
                tie_losses=int(((pred!=labels)&(gap==0)).sum()),
                losses=np.flatnonzero(pred!=labels).tolist(),ties=np.flatnonzero(tied).tolist(),
                predictions=pred.tolist())

def inspect(out,meta,h,labels,weights=None):
    n,d=h.shape
    k=64
    x=h.astype('float64')
    ids=np.arange(n)
    base=packet(out,'base.f32',meta).reshape(n,k)
    if weights is not None:
        exact=x@weights.T
        require(np.all(np.abs(base-exact)<=(np.abs(x)@np.abs(weights).T)*fp32_bound(2*d)+1e-12),'base')
    max_range=max(max(s)-min(s) for s in base)
    c=meta['c']
    require(type(c)==int and not c&(c-1) and c/2<2*(1+max_range)<=c,'scale')
    ideal=base[ids,labels,None]-base+c*(np.arange(k)[None,:]-labels[:,None])**2
    report=dict(c=c,max_base_range=max_range,base=decisions(base,labels),arms={})
    for label,fmt in [('single','<f4'),('half','<f2')]:
        values=packet(out,label+'.bin',meta,fmt).reshape(3,k+d)
        for rank in (2,3):
            v,u=np.split(values[:rank].T,[d])
            name=f'{label}{rank}'
            raw=packet(out,name+'.raw.f32',meta).reshape(n,k)
            cap=packet(out,name+'.cap.f32',meta).reshape(n,k)
            deviation=validate_projection(raw,base,x,v,u)
            err=np.abs(30*np.tanh(raw/30)-cap)
            require(err.max()<1e-5,'wrong cap')
            actual=raw[ids,labels,None]-raw
            row=decisions(raw,labels)
            col=decisions(cap,labels)
            gapdiff=np.max(np.abs(actual-ideal),axis=1)
            report['arms'][name]=dict(raw=row,cap=col,rank=rank,
                   bytes=rank*(d+k)*np.dtype(fmt).itemsize,
                   weight_norm=float(np.linalg.norm(u@v.T)),
                   a_norm=float(np.linalg.norm(v)),b_norm=float(np.linalg.norm(u)),
                   max_fp32_deviation=deviation,max_cap_deviation=float(err.max()),
                   max_margin_error=float(gapdiff.max()),mean_worst_margin_error=float(gapdiff.mean()))
    two,three=[report['arms'][k] for k in ['single2','single3']]
    gates=[two['raw']['strict']==n,two['cap']['tie_losses']>0,three['cap']['strict']==n==three['raw']['strict']]
    report.update(gates=gates,pass_joint=all(gates))
    return report

if __name__=='__main__':
    h,y=fitting(Path(sys.argv[1]))
    side=Path(sys.argv[2])
    meta=json.loads((side/'meta.json').read_text())
    require(meta['head']==BASE and meta['source']==SOURCE and meta['threads']==1,'source')
    weights=None
    if sys.argv[3:]==['--checkpoint']:
        from independent import read_selected
        raw=read_selected(Path(os.environ['MODEL']))
        require(hashlib.sha256(raw).hexdigest()==BASE,'bytes')
        weights=(np.frombuffer(raw,dtype='<u2').astype('<u4')<<16).view('<f4').reshape(64,2304).astype('float64')
    report=inspect(side/'runs',meta,h,np.frombuffer(y,dtype='uint8').astype(int),weights)
    # Keep diagnostics above 1e-12 stable across independent BLAS implementations.
    def quantize(x):
        if isinstance(x,dict):return {k:quantize(v) for k,v in x.items()}
        if isinstance(x,float):return float('%.5g'%x)
        return x
    print(json.dumps(quantize(report),indent=1))
