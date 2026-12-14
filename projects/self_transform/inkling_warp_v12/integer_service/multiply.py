"""Projection-only binding. No scratch apart from output and native accumulators."""
import os,ctypes as c
import numpy as np
from product import H,W,verify,require,MAX_ROWS


def reader():
    api=c.PyDLL(os.environ['DOT_GRID'])
    p,i=c.c_void_p,c.c_int
    api.grid16.argtypes=[p,p,i,p,i,i,i,p]
    api.grid16.restype=i
    for k in ['wide16','readers']:
        fn=getattr(api,k)
        fn.argtypes=[]
        fn.restype=i
    return api


def multiply(api,w,e,x):
    verify(w,'<u2',(H,W))
    verify(e,'i1',(H,))
    n=len(x)
    require(0<n<=MAX_ROWS,'batch')
    verify(x,'<f4',(n,W))
    y=np.empty((n,H),dtype='<f4')
    rc=api.grid16(w.ctypes.data,e.ctypes.data,16,x.ctypes.data,n,H,W,y.ctypes.data)
    require(rc==0,'integer read')
    return y
