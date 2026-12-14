"""Small-scope numerical self-test with no access to model weights."""
import numpy as np
from contrast import attach,ptr,live,flat,WORDS,check,SEG


def test():
    api=attach()
    r=np.random.default_rng(4081)
    x=r.integers(0x1055,0x3e80,WORDS,dtype='<u2')
    x[::2]|=0x8000
    x[:,:,:8]=[0,32768,1,32769,64,0x148a,0x2c11,0xbc00]
    f=r.standard_normal((4,3,21504),dtype='<f4')*np.float32(0.01)
    # Include zero shifts and cancellation.
    f[0,:,:8]=0
    f[1,:,:]=f[0,:,:]
    f[1,:,12288:]*=-1
    clean=flat(x)
    capacity=np.empty(SEG,'<u4')
    dest=np.empty_like(x)
    leaves=np.empty((3,72,32),'u1')
    dig=np.empty((4,32),'u1')
    for target in (1,15):
        check(api.extent(ptr(x),ptr(f),target,ptr(capacity))==0,'capacities')
        k=int(max(capacity))
        check(k>0,'counts')
        a=np.zeros((SEG,1152+k),'<u4')
        b=np.zeros_like(a)
        def enter(src,ref,old,new,i,j):
            return api.transfer_extra(ptr(src),ptr(ref),ptr(f),old,new,0 if ref is not None else k,
                                      ptr(i),ptr(j),ptr(leaves),ptr(dig))
        check(enter(x,None,0,target,b,b)<0 and flat(x)==clean,'alias')
        check(not enter(dest,x,0,target,None,None),'backed')
        check(not enter(x,None,0,target,a,b),'sparse')
        check(flat(dest)==flat(x) and b[:,:1152].sum(1).tolist()==capacity.tolist(),'ordinary')
        check(not enter(x,None,target,0,b,a) and flat(x)==clean,'inverse')
        check(not b.any() and not a.any(),'empty')
    print('Checked two synthetic 21,233,664-word destinations, rejected shared streams and recovered every word.')


if __name__=='__main__':test()
