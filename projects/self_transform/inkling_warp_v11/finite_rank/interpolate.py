"""One frozen interpolation, two real-equivalent decision rules, two storage types."""
import json, os, resource, sys, time, platform
from pathlib import Path

import numpy as np
import torch
from upper import sha,inputs,N,D,check
from calibrate import read

def write(out,name,value):
    raw=np.ascontiguousarray(value).tobytes()
    with open(out/name,'xb') as fp:fp.write(raw)
    return sha(raw)

def build(h,y,w,out):
    start=time.monotonic()
    torch.set_num_threads(1)
    x=torch.from_numpy(h.copy()).float()
    z=torch.from_numpy(w.copy()).float()
    initial=(x@z.T).numpy()
    c=1<<int(np.ceil(np.log2(2*(1+(np.ptp(initial.astype(np.float64),axis=1)).max()))))
    a=y.astype('float64')-32
    b=np.arange(len(w),dtype='float64')-32
    targets=np.column_stack((2*c*a,np.full(len(a),-c),-c*a*a))
    u=np.column_stack((b,b*b,np.ones(len(w))))
    q,r=np.linalg.qr(h.T.astype(np.float64),mode='reduced')
    v=q@np.linalg.solve(r.T,targets)
    scale=np.rint(np.log2(np.sqrt(np.linalg.norm(v,axis=0)/np.linalg.norm(u,axis=0)))).astype(int)
    u=np.ldexp(u,scale)
    v=np.ldexp(v,-scale)
    check(np.max(np.abs((h@v)@u.T-targets@np.column_stack((b,b*b,np.ones(len(w)))).T))<1e-5,'solve')
    seals={'base.f32':write(out,'base.f32',initial)}
    for key,dtype in [('single','<f4'),('half','<f2')]:
        arr=np.column_stack((v.T,u.T)).astype(dtype)
        check(np.all(np.isfinite(arr)),'factor overflow')
        name=key+'.bin'
        seals[name]=write(out,name,arr)
        loaded=torch.from_numpy(np.fromfile(out/name,dtype).reshape(3,-1)).float()
        for k in (2,3):
            # Copy to the same contiguous formats used by the trained readouts.
            A=loaded[:k,:h.shape[1]].contiguous()
            B=loaded[:k,h.shape[1]:].T.contiguous()
            raw=torch.from_numpy(initial)+((x@A.T)@B.T)
            capped=30*torch.tanh(raw/30)
            for suff,value in [('raw',raw),('cap',capped)]:
                name=f'{key}{k}.{suff}.f32'
                seals[name]=write(out,name,value.numpy())
    return dict(c=c,powers=scale.tolist(),seals=seals,seconds=time.monotonic()-start)

if __name__=='__main__':
    data=Path(os.environ['FIRST'])/'runs'
    out=Path(sys.argv[1])
    out.mkdir()
    h,y,source=inputs(data)
    weights=read(Path(os.environ['MODEL']))
    check(sha(weights)=='bc4292c5a0e42cf479f15dc118ccbe030d34d1fd642922c171f373c39fc30c1f','base')
    w=(weights.astype('<u4')<<16).view('<f4')
    receipt=build(h,y,w,out)
    receipt.update(head=sha(weights),source=source,torch=torch.__version__,numpy=np.__version__,
                   process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   platform=platform.platform(),threads=torch.get_num_threads())
    print(json.dumps(receipt,indent=2))
