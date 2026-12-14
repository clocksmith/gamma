"""Fresh, independent FP64 product check before integrating with a language model."""
import json,os,sys
from pathlib import Path
import numpy as np
from holder import Grid,owner,native,read,load,live,RAW
from product import H,W,require,sha
from multiply import reader,multiply

HERE=Path(__file__).resolve().parent


def malformed(api,w,e,x):
    out=np.full((1,H),-91.,'<f4')
    for t,n,m,d in ((0,1,H,W),(16,-1,H,W),(16,901,H,W),(16,1,H,W+1),(16,1,H-1,W)):
        code=api.grid16(w.ctypes.data,e.ctypes.data,t,x.ctypes.data,n,m,d,out.ctypes.data)
        require(code<0 and (out==-91).all(),'validation')
    for bad in (-31,-7):
        wrong=e.copy()
        wrong[-1]=bad
        code=api.grid16(w.ctypes.data,wrong.ctypes.data,16,x.ctypes.data,1,H,W,out.ctypes.data)
        require(code==-2 and (out==-91).all(),'exponent')


def check(api,w,e,x):
    start=[sha(m) for m in (w,e,x)]
    high=x.astype('<f8')
    expected=np.empty((len(x),H),'<f8')
    for j in range(0,H,32):
        rows=np.ldexp(w[j:j+32].view('<i2').astype('<f8'),e[j:j+32,None])
        expected[:,j:j+32]=high@rows.T
    rows.fill(0)
    stamps=[]
    for n in (1,3,8,13):
        y=multiply(api,w,e,x[:n])
        err=float(np.linalg.norm(y.astype('d')-expected[:n])/np.linalg.norm(expected[:n]))
        require(err<1.e-5 and np.isfinite(y).all(),'FP64 product')
        stamps.append((sha(y),err))
    require([sha(m) for m in (w,e,x)]==start,'read-only')
    return dict(input=start,result=stamps)


def run(real):
    api=reader()
    rng=np.random.default_rng(2917888)
    x=rng.normal(size=(13,W)).astype('<f4')
    w=rng.integers(0,65536,(H,W),dtype='<u2')
    w[:,:6]=[0,1,32767,32768,65535,65534]
    e=np.resize(np.arange(-30,-7,dtype='i1'),H)
    malformed(api,w,e,x)
    logs={'stress':check(api,w,e,x)}
    del w,e
    if real:
        lib=native()
        inputs=load(HERE/'../integer_bridge/grouped.json')['sites']
        f,_=live.packets()
        w=read()
        before=owner.flat(w)
        require(before==[inputs[t]['source'] for t in owner.SITES],'source')
        for mode in (1,2):
            o=Grid(lib,w,f,mode,inputs)
            for mask in range(16):
                r=o.change(mask)
                require(r==o.check(inputs),'registered state')
                for i,k in enumerate(owner.SITES):
                    logs[f'{mode}/{mask}/{k}']=check(api,w[i],o.e[i],x)
            o.change(RAW)
            o.check(inputs)
            require(before==owner.flat(w),'source after reads')
    errs=[v for log in logs.values() for _,v in log['result']]
    return dict(threads=api.readers(),width=api.wide16(),library=sha(Path(os.environ['DOT_GRID']).read_bytes()),
            n=len(errs),max_relative=max(errs),hashes=logs)


if __name__=='__main__':
    require(sys.argv[1:] in (['--actual'],['--stress']),'mode')
    print(json.dumps(run(sys.argv[1]=='--actual'),sort_keys=True,separators=(',',':'),allow_nan=False))
