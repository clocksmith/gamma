"""A two-byte GEMM interface for the three resident sites, no materialized view."""
import ctypes as c
import hashlib,os
from pathlib import Path
import numpy as np

H,W=2304,3072
SITES=(11,17,23)
MAX_ROWS=900
MAX_RANK=16


def require(ok,msg):
    if not ok:raise ValueError(msg)


def sha(x):return hashlib.sha256(memoryview(x).cast('B')).hexdigest()


def get_lib():
    lib=c.PyDLL(os.environ['PRODUCT_LIB'])
    ptr=c.c_void_p
    i=c.c_int
    lib.apply16.argtypes=[ptr,i,ptr,i,i,i,ptr,ptr,i,ptr,ptr]
    lib.apply16.restype=i
    for k in ('readers','wide16'):
        j=getattr(lib,k)
        j.argtypes=[]
        j.restype=i
    return lib


def verify(v,dtype,shape):
    require(isinstance(v,np.ndarray) and v.shape==shape and v.dtype==dtype and
            v.flags.c_contiguous and v.flags.aligned,'buffer')


def checked_pair(a,b):
    require(0<a.shape[0]<=MAX_RANK,'rank')
    r=a.shape[0]
    verify(a,'<f4',(r,W))
    verify(b,'<f4',(H,r))
    return r


def dot(lib,w,half,x,pair=None):
    verify(w,'<u2',(H,W))
    require(type(half) is bool,'format')
    n=len(x)
    require(0<n<=MAX_ROWS,'lanes')
    verify(x,'<f4',(n,W))
    r=0
    u=v=p=None
    if pair is not None:
        a,b=pair
        r=checked_pair(a,b)
        u,v=a.ctypes.data,b.ctypes.data
        extra=np.empty((n,r),dtype='<f4')
        p=extra.ctypes.data
    y=np.empty((n,H),dtype='<f4')
    rc=lib.apply16(w.ctypes.data,int(half),x.ctypes.data,n,H,W,u,v,r,p,y.ctypes.data)
    require(rc==0,'dot product')
    return y


def pack(items):
    """Pack independent active programs for ONE unmerged call per site.
    A single item already has exactly the layout required for that call.
    """
    if not items:return None,0
    if len(items)==1:
        checked_pair(*items[0])
        return items[0],0
    a,b=zip(*items)
    for pair in items:checked_pair(*pair)
    pair=(np.concatenate(a,axis=0),np.concatenate(b,axis=1))
    checked_pair(*pair)
    return pair,sum(v.nbytes for v in pair)


def models(programs):
    values={}
    n=0
    for i in SITES:
        pair,charge=pack([p[i] for p in programs])
        if pair is not None:values[i]=pair
        n+=charge
    return values,n
