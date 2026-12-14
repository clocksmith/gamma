"""Exact discrete path minimization for the current binary64 targets and table."""
import ctypes as c
import os
from functools import lru_cache
from pathlib import Path
import numpy as np

def require(flag,description):
    if not flag:raise ValueError(description)

@lru_cache(None)
def _load():
    prog=c.CDLL(str(Path(os.environ['PATH_SEARCH']).resolve(strict=True)))
    f=prog.pt_path
    f.restype=c.c_int
    f.argtypes=[c.c_int,c.c_int,c.c_int,c.c_void_p,c.c_void_p,c.c_double,c.c_void_p,c.c_void_p]
    return f

def solve(seq,tab,b,scale=1.):
    a=np.ascontiguousarray(seq,dtype=np.float64)
    g=np.ascontiguousarray(tab,dtype=np.float64)
    require(b in (1,2,3) and g.shape==(16,1<<(2*b),2),'trellis shape')
    require(a.ndim==3 and a.shape[-1]==2 and 0<a.shape[0]<=8192 and 0<a.shape[1]<=65536,'sequence shape')
    require(np.isfinite(scale) and scale>0 and np.isfinite(a).all() and np.isfinite(g).all(),'numeric inputs')
    symbols=np.empty(a.shape[:2],dtype='u1')
    costs=np.empty(len(a),dtype=np.float64)
    rc=_load()(*symbols.shape,b,a.ctypes.data,g.ctypes.data,scale,symbols.ctypes.data,costs.ctypes.data)
    require(rc==0,'unreachable state or failed dispatch')
    return symbols,costs

def edges(symbols,b):
    require(symbols.dtype==np.uint8 and b in (1,2,3) and symbols.ndim>=1 and
            symbols.size>0 and int(symbols.max())<1<<(2*b),'edge labels')
    # A symbol contributes at least two bits. The current edge needs at most two preceding symbols.
    q=symbols.astype('i4')
    step=2*b
    start=np.zeros_like(q)
    start[...,1:]=q[...,:-1]
    if b==1:start[...,2:]+=q[...,:-2]<<step
    return ((start&15)<<step)|q

def restore(symbols,b,tab):
    return tab.reshape(-1,2)[edges(symbols,b)]
