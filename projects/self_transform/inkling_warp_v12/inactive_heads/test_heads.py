"""Admission, carrier damage, inactive-coordinate probes and invalid shapes."""
import ctypes as c
import numpy as np
from shared import native,library,writer,dot,fixtures,need
from crosscheck import tile


def test():
    api=native()
    p,i=c.c_void_p,c.c_int
    api.admission_test.argtypes=[p,i,p]
    api.admission_test.restype=i
    api.corruption_test.argtypes=[p]
    api.corruption_test.restype=i
    raw=writer.packets()
    menu=np.frombuffer(b''.join(raw),'i1')
    args=menu.ctypes.data
    # Positive and negative signed zeros, subnormals, row extremes and
    # the first and last cell in unedited regions.
    w=np.full((32,3072),0x3c00,'<u2')
    for count in range(9):
        w[0,:count]=0
        for mode in (1,2):
            need(api.admission_test(w.ctypes.data,mode,args)==0,'partial byte')
    w.fill(0x3c00)
    w[0,:8]=[0,32768,1,32769,128,32896,127,32895]
    w[0,256:264]=w[0,:8]
    w[-1,-2:]=[0x3f80,0xbf80]
    first=w.copy()
    for mode in (1,2):need(api.admission_test(w.ctypes.data,mode,args)==0,'valid')
    need(api.corruption_test(w.ctypes.data)==16 and np.array_equal(first,w),'padding corruption')
    w[-1,-1]|=0x4000
    need(api.admission_test(w.ctypes.data,2,args)>0,'nonzero occupancy accepted')
    w.fill(0)
    w[:,300]=0x3e00
    need(api.admission_test(w.ctypes.data,2,args)>0,'overflowing stream')
    need(api.admission_test(w.ctypes.data,1,args)>0,'side allocation limit')
    x=fixtures()
    lib=library()
    rng=np.random.default_rng(621)
    full=rng.integers(-20000,20001,(2304,3072),dtype='i2').view('<u2')
    undisturbed=full.reshape(2304,8,3,128)[:,:,2,:]
    undisturbed[:]=(undisturbed&0x83ff)|0x3800
    e=rng.integers(-23,-7,size=2304,dtype='i1')
    clean=dot(lib,full,e,1,x[:8])
    undisturbed[:]|=0x4000
    same=dot(lib,full,e,2,x[:8])
    need(np.array_equal(clean.view('u4'),same.view('u4')),'masked product')
    val=tile(full[:32],e[:32],2)
    need(np.linalg.norm(clean[:,:32]-x[:8].astype('d')@val.astype('d').T)/np.linalg.norm(clean[:,:32])<1e-5,
         'numerical check')
    fail=np.full((1,2304),77.,'<f4')
    for mode,n,h,d in [(0,1,2304,3072),(3,1,2304,3072),(2,1,2,3072),(2,-1,2304,3072),(2,901,2304,3072)]:
        code=lib.heads16(full.ctypes.data,e.ctypes.data,mode,x.ctypes.data,n,h,d,fail.ctypes.data)
        need(code==-1 and np.all(fail==77.),'shape')
    e[-1]=-24
    code=lib.heads16(full.ctypes.data,e.ctypes.data,2,x.ctypes.data,1,2304,3072,fail.ctypes.data)
    need(code==-2 and np.all(fail==77.),'bad scale')
    print('Carrier capacity, damaged suffixes, signed zeros and product masks checked.')


if __name__=='__main__':test()
