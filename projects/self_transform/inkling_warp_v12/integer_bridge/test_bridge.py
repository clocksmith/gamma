"""Check the bounded alphabet, deliberate preflight failures and state poisoning."""
import ctypes as c
import numpy as np
import holder as h
from holder import need,digest,owner


def exercise():
    api=h.native()
    api.grid_fields.argtypes=[c.c_int,np.ctypeslib.ndpointer('<u2',shape=(32514,2),flags='C_CONTIGUOUS,WRITEABLE')]
    api.grid_fields.restype=c.c_int
    ref=h.load('grouped.json')
    table=np.empty((32514,2),'<u2')
    need([q['e'] for q in ref['alphabet']]==list(range(-30,-7)),'exponents')
    for row in ref['alphabet']:
        need(api.grid_fields(row['e'],table)==0 and digest(table).hex()==row['fields'],'closed form')
    for e in (-31,-7):need(api.grid_fields(e,table)<0,'exponent rejected')
    f=np.zeros((4,3,21504),'<f4')
    w=np.full(owner.WORDS,0x3d80,'<u2')
    errors=[]
    def check(rc):
        before=digest(w)
        result=h.bounds(api,w,f,2)[0]
        need(result==rc and digest(w)==before,('preflight',rc,result))
        errors.append(rc)
    w[0,0,0]=0x7fc0
    check(1)
    w[0,0,:]=1
    check(1)
    w[0,:32,:]=0
    w[0,:32,0]=0x3d80
    check(2)
    w.fill(0x3d80)
    f[0,0,0]=f[0,0,12288]=1
    check(8)
    f[0,0,0]=np.inf
    check(4)
    f.fill(0)
    # Explicit zeros of both signs and subnormal pairs next to large carriers.
    w[:,:,:6]=[0,32768,1,32769,0x3a00,0xba00]
    f[0,:,0:6]=np.array([1,-1,1,-1,1,-1],'<f4')
    f[0,:,12288::4]=.015625
    check(0)
    e=h.bounds(api,w,f,2)[1]
    leaves=np.empty((3,72,32),'u1')
    root=np.empty((4,32),'u1')
    start=digest(w)
    def transfer(a,b,m=2):
        return api.bridge_change(w,f,m,a,b,e,None,None,0,leaves,root)
    for args in ((-1,-1),(-1,16),(-2,0),(0,-1,0),(0,1,1)):
        need(transfer(*args)<0 and digest(w)==start,'state rejected')
    for a,b in ((-1,1),(1,7),(7,6),(6,-1)):need(transfer(a,b)==0,'cycle')
    need(digest(w)==start,'exact synthetic')
    print('alphabet',len(ref['alphabet'])*len(table),'rejection codes',errors,'signed-zero cycle passed')


if __name__=='__main__':exercise()
