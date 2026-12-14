"""Matmul parity only. Reference temporaries never enter the resident program."""
from pathlib import Path
import json,platform,sys,os
import numpy as np
import product as p
from product import require,sha,H,W

HERE=Path(__file__).resolve().parent
FLOAT='<f4'


def expanded(w,half):
    return w.view('<f2').astype('<f8') if half else (w.astype('<u4')<<16).view('<f4').astype('<f8')


def relative(y,ref):
    z=np.linalg.norm(y.astype('<f8')-ref)
    a=np.linalg.norm(ref)
    if a==0:require(z==0,'zero dot')
    return 0. if a==0 else float(z/a)


def arrays(text):
    b=json.loads((HERE/'../narrow_merge/direct.json').read_bytes())['roots']
    if text:
        for site in p.SITES:
            raw=sys.stdin.buffer.read(2*W*H)
            x=np.frombuffer(raw,'<u2')
            require(len(x)==W*H and sha(x)==b[str(site)],'real input')
            yield str(site),x.reshape(H,W)
        require(not sys.stdin.buffer.read(1),'trailing data')
    else:
        g=np.random.default_rng(15516)
        buf=(g.normal(size=(H,W)).astype(FLOAT)*np.float32(.02)).view('<u4')
        words=(buf>>16).astype('<u2')
        words[0,:10]=[0,32768,1,32769,127,0x807f,0x80,0x8080,0x3f80,0xbf80]
        yield 'adversarial',words


def rejects(api,w,x):
    out=np.full((1,H),-5.,dtype=FLOAT)
    for f,n,h,d,r in [(2,1,H,W,0),(0,0,H,W,0),(0,901,H,W,0),(0,1,H+1,W,0),
                        (1,1,H,W+1,0),(1,1,H,W,17),(1,1,H,W,4)]:
        rc=api.apply16(w.ctypes.data,f,x.ctypes.data,n,h,d,None,None,r,None,out.ctypes.data)
        require(rc<0 and (out==-5).all(),'refusal before write')


def projections(api,site,w,half):
    root=sha(w)
    g=np.random.default_rng(451)
    x=g.normal(size=(13,W)).astype(FLOAT)
    rejects(api,w,x)
    weights=expanded(w,half)
    fixed=x.astype('<f8')@weights.T
    del weights
    factors=[(np.ascontiguousarray(g.standard_normal((r,W))*.05,dtype=FLOAT),
              np.ascontiguousarray(g.standard_normal((H,r))*.05,dtype=FLOAT)) for r in (1,4,4,4)]
    data=[]
    for count in (0,1,2,3,4):
        high=fixed.copy()
        for a,b in factors[:count]:high+=(x.astype('<f8')@a.T)@b.T
        pair,extra=p.pack(factors[:count])
        last=None
        for n in (1,3,8,13):
            estimate=p.dot(api,w,half,x[:n],pair)
            err=relative(estimate,high[:n])
            require(err<.00001 and np.isfinite(estimate).all(),'discrepancy')
            if last is not None:require(relative(estimate[:len(last)],last)<1.e-6,'dependent lanes')
            last=estimate
            data.append(dict(lanes=n,programs=count,packed=extra,rank=(0 if pair is None else len(pair[0])),
                             sha=sha(estimate),relative=err))
    require(sha(w)==root,'changed weights')
    return dict(site=site,half=half,root=root,records=data)


def run(real):
    backend=p.get_lib()
    logs=[]
    for key,bf in arrays(real):
        logs.append(projections(backend,key,bf,False))
        fp=expanded(bf,False).astype('<f2').view('<u2')
        if not real:fp[0,:10]=[0,32768,1,32769,1023,0x83ff,1024,0x8400,0x3c00,0xbc00]
        logs.append(projections(backend,key,fp,True))
    errs=[x['relative'] for row in logs for x in row['records']]
    print(json.dumps(dict(revision=sha(np.fromfile(os.environ['PRODUCT_LIB'],'u1')),real=real,
             platform=platform.machine(),threads=backend.readers(),simd=backend.wide16(),comparisons=len(errs),
             max_relative=max(errs),products=logs),sort_keys=True,indent=1))


if __name__=='__main__':
    require(sys.argv[1:] in (['--actual'],['--test']),'switch')
    run(sys.argv[1]=='--actual')
