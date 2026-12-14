"""Exactly 22 recoverable bits per pair on accepted rows. No saved weight bytes."""
import ctypes as C
import os
from functools import lru_cache
import numpy as np
from shell import WIDTH, DC, u32_scramble, need

ROW=3168
@lru_cache(None)
def lib():
    api=C.CDLL(os.environ['ORBIT_LIB'])
    api.row_carrier.argtypes=[C.c_int,C.c_int,C.c_void_p,C.c_void_p,C.c_void_p]
    api.row_carrier.restype=C.c_int
    return api

def convert(data,rev=False):
    need(isinstance(data,np.ndarray) and data.ndim==2 and 1<=len(data)<=4096 and
        data.flags.aligned and data.flags.c_contiguous,'carrier layout')
    sizes=np.empty(len(data),'<i4')
    if rev:
        need(data.shape[1]==ROW and data.dtype==np.uint8,'coded row')
        x=np.empty((len(data),WIDTH),'<u2');q=data
    else:
        need(data.shape[1]==WIDTH and data.dtype==np.uint16,'BF16 row')
        x=data;q=np.empty((len(data),ROW),'u1')
    flag=lib().row_carrier(len(data),int(rev),x.ctypes.data,q.ctypes.data,sizes.ctypes.data)
    need(flag==0,'row failure '+str(flag))
    return (x if rev else q),sizes

def spread(x):
    need(x.ndim==2 and x.dtype==np.uint8 and x.shape[1]==ROW,'packet field')
    z=np.unpackbits(x,axis=1,bitorder='little').reshape(len(x),DC,22)
    a=z@(np.uint32(1)<<np.arange(22,dtype='<u4'))
    return a^(u32_scramble(a.size).reshape(a.shape)&((1<<22)-1))
def collect(a):
    need(a.ndim==2 and a.shape[1]==DC and a.dtype==np.uint32 and np.all(a<1<<22),'state field')
    w=a^(u32_scramble(a.size).reshape(a.shape)&((1<<22)-1))
    v=((w[:,:,None]>>np.arange(22,dtype='<u4'))&1).astype('u1')
    return np.packbits(v.reshape(len(a),-1),axis=1,bitorder='little')
