"""Second attempt. The same row scales and ordinals, a 32-row carrier pool."""
import oracle as prior
import numpy as np
import json,sys

B=32
CAP=32768


def pooled(words,tab):
    prior.need(words.shape==(B,prior.D),'full block')
    x=prior.floats(words).astype('d')
    peaks=np.max(np.abs(x),axis=1)
    levels=np.arange(prior.LOW-1,prior.HIGH+1,dtype='i4')
    e=levels[np.searchsorted(np.ldexp(24576.,levels),peaks)]
    prior.need(e.min()>=prior.LOW and e.max()<=prior.HIGH and np.all(peaks<=1.),'step')
    scale=np.ldexp(1.,e[:,None])
    q=np.rint(x/scale).astype('i4')
    fields=tab[(e-prior.LOW)[:,None],words].reshape(-1,2)
    relevant=fields[fields[:,0]>0]
    n=int(relevant[:,0].sum())
    shifts=np.arange(15,dtype='u2')
    stream=((relevant[:,1,None]>>shifts)&1)[shifts<relevant[:,0,None]]
    v=q.T.copy()
    donors=np.flatnonzero(np.abs(v)>=256)
    prior.need(len(stream)==n and n<=min(CAP,len(donors)),'capacity')
    selected=donors[:n]
    v.flat[selected]=v.flat[selected]+np.sign(v.flat[selected])*stream
    v=v.T.copy()
    prior.need(abs(v).max()<=24577 and (abs(v*scale-x)/scale).max()<=1,'error')
    return e.astype('i1'),scale,q,v,np.array([[len(donors)-n,n,int(stream.sum())]],dtype='<u4')


def reference():
    prior.need(prior.STEP==B,'reference size')
    prior.row_codes=pooled
    result=prior.oracle()
    for site in result['sites'].values():site['block_ledger']=site.pop('row_ledger')
    return result


if __name__=='__main__':
    prior.need(sys.argv[1:]==['--stream'],'mode')
    print(json.dumps(reference(),sort_keys=True,indent=1,allow_nan=False))
