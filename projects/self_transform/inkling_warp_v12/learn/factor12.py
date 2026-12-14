"""Factor transport with explicit scale and header charges. No pickle or executable content."""
from __future__ import annotations
import numpy as np
import torch as t
import program12 as cl
from backprop import SITES,quantize


def pack(lora):
    raw=cl.HEADER.pack(b'LR12',1,lora.rank,int(lora.byte),cl.PIN[:8])
    for i in SITES:
        for dim,x in zip((1,0),lora.param[i]):
            if lora.byte:
                q,s=quantize(x,dim)
                raw+=q.numpy().tobytes()+s.numpy().astype('<f4').tobytes()
            else:
                raw+=x.detach().numpy().astype('<f4').tobytes()
    return raw+cl.sha(raw)


def unpack(raw):
    cl.require(isinstance(raw,bytes) and len(raw)>=48 and cl.sha(raw[:-32])==raw[-32:],'LR12 digest')
    magic,ver,r,byte,tag=cl.HEADER.unpack_from(raw)
    cl.require(magic==b'LR12' and ver==1 and tag==cl.PIN[:8] and r in (1,2,4) and byte in (0,1),'adapter')
    spec=16+3*r*((cl.H+cl.W)*(1 if byte else 4)+8*byte)+32
    cl.require(len(raw)==spec,'charge')
    p=16
    def read(shape,dtype):
        nonlocal p
        a=np.frombuffer(raw,dtype=dtype,count=int(np.prod(shape)),offset=p).reshape(shape).copy()
        p+=a.nbytes
        return t.from_numpy(a)
    tensors={}
    for i in SITES:
        u=[]
        for shape,ss in [((r,cl.W),(r,1)),((cl.H,r),(1,r))]:
            if byte:
                q=read(shape,'i1')
                s=read(ss,'<f4')
                cl.require(bool((s>0).all()) and int(q.min())>=-127,'noncanonical factor')
                x=q.float()*s
            else:x=read(shape,'<f4')
            cl.require(bool(t.isfinite(x).all()),'numerical adapter')
            u.append(x)
        tensors[i]=tuple(u)
    cl.require(p==len(raw)-32,'extent')
    return tensors
