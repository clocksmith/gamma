"""One live owner. The reader consumes the high bit only during BF16 return."""
from __future__ import annotations
import ctypes as c
from pathlib import Path
import json,os
import numpy as np
import product
import writer

MIX={1:'index',2:'masked'}
HERE=Path(__file__).resolve().parent
need=writer.need
digest=writer.digest
now=writer.now


def native():
    need(Path(os.environ['MAP_LIB']).resolve()==Path(os.environ['MASK_LIB']).resolve(),'hybrid path')
    return writer.native()


def convert(ref):
    core={}
    for s,a in ref['sites'].items():
        states={writer.TAGS[mode]:{k:v[name] for k,v in a['states'].items()} for mode,name in MIX.items()}
        core[s]=dict(source=a['source']['flat'],exponents=a['exponents'],results=states)
    return dict(sites=core,packets=ref['packets'])


def original():
    return writer.holder.load(HERE/'expected.json')


def pack_metadata(o,ref):
    if o.mode==1:
        need(o.count==ref['side_bytes'] and o.offset.nbytes==ref['offset_bytes'] and
             digest(o.side).hex()==ref['side'] and digest(o.offset).hex()==ref['offsets'],'side charges')
    else:need(o.count==0 and o.offset is o.side is None,'unexpected index')


def library():
    lib=c.PyDLL(os.environ['HYBRID_DOT'])
    p,i=c.c_void_p,c.c_int
    lib.heads16.argtypes=[p,p,i,p,i,i,i,p]
    lib.heads16.restype=i
    for k in ('wide16','readers'):
        fn=getattr(lib,k)
        fn.argtypes=[]
        fn.restype=i
    return lib


def dot(lib,w,e,mode,x):
    product.verify(w,'<u2',(2304,3072))
    product.verify(e,'i1',(2304,))
    n=len(x)
    need(type(mode) is int and mode in MIX and 0<n<=product.MAX_ROWS,'request')
    product.verify(x,'<f4',(n,3072))
    y=np.empty((n,2304),'<f4')
    need(lib.heads16(w.ctypes.data,e.ctypes.data,mode,x.ctypes.data,n,2304,3072,y.ctypes.data)==0,'product')
    return y


def fixtures():
    rng=np.random.default_rng(121742)
    x=rng.normal(size=(128,3072)).astype('<f4')
    # Isolate the two numerical types, including both signs.
    x[0]=np.where(np.arange(3072)%384>=256,x[0],0.)
    x[1]=np.where(np.arange(3072)%384<256,x[1],0.)
    return x


def boundaries():
    # Keep BF16 at entry and at exit, with 100 active-state moves.
    return [0]+list(writer.SEQ)*10+[-1]
