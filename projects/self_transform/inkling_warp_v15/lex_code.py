"""Token-indexed detector program with a 32 bit atom and no learned codebook."""
from hashlib import sha256
import json
import struct

import numpy as np
import torch as t
from taps import center,restore,fp

N=200058
D=2304
K=38
HEADER=struct.Struct('<4sHHI')
RULES=('native','shuffled','generated')
MASK=(1<<18)-1


def words(idx,coefs):
    assert idx.shape==coefs.shape and np.all((idx>=0)&(idx<N))
    h=coefs.astype('<f2')
    assert np.isfinite(h).all()
    w=h.view('<u2').astype('<u4')
    # Remove two mantissa bits before putting the row index in their places.
    return (idx.astype('<u4')|((w&0xfffc)<<16)).astype('<u4')


def split(code):
    idx=(code&MASK).astype('<i8')
    assert idx.max()<N
    coefs=((code>>16)&0xfffc).astype('<u2').view('<f2').astype('<f4')
    assert np.isfinite(coefs).all()
    return idx,coefs


def make(local,mu,prior,rule):
    labels,fields,p=local
    names=json.dumps([labels,fields],separators=(',',':')).encode()
    raw=HEADER.pack(b'LEX1',RULES.index(rule),K,len(names))+names+center(mu.numpy())
    for v in ('length','bias','bind','count'):raw+=fp(p[v])
    for k in labels:raw+=prior['action',k].tobytes()
    for k in ['']+fields:raw+=prior['field',k].tobytes()
    blob=raw+sha256(raw).digest()
    assert len(blob)<=16384
    return blob


def unpack(blob):
    raw=blob[:-32]
    assert len(blob)<=16384 and sha256(raw).digest()==blob[-32:]
    magic,rule,k,length=HEADER.unpack_from(raw)
    assert magic==b'LEX1' and k==K and rule<len(RULES)
    offset=HEADER.size
    def take(n):
        nonlocal offset
        b=raw[offset:offset+n]
        offset+=n
        assert len(b)==n
        return b
    labels,fields=json.loads(take(length))
    n,m=len(labels),len(fields)
    mu=restore(take(2592))
    def read(*shape):
        return t.from_numpy(np.frombuffer(take(int(np.prod(shape))*2),dtype='<f2').reshape(shape).astype('f'))
    p=dict(length=read(8,m+1),bias=read(m+1),bind=read(n,m),count=read(4))
    q=2*n+5*(m+1)
    code=np.frombuffer(take(q*K*4),dtype='<u4').reshape(q,K)
    assert offset==len(raw)
    return labels,fields,mu,p,code,RULES[rule]


def expand(blob,bank):
    labels,fields,mu,p,code,rule=unpack(blob)
    idx,coefs=split(code)
    # Deterministic accumulation order, no expanded vocabulary cache.
    w=t.zeros(len(code),D)
    for i in range(K):
        w+=bank[t.from_numpy(idx[:,i])]*t.from_numpy(coefs[:,i,None])
    n=len(labels)
    p['choose']=w[:2*n].view(n,2*D).T.contiguous()
    p['read']=w[2*n:].view(-1,5,D).permute(2,1,0).reshape(D,-1).contiguous()
    assert all(t.isfinite(x).all() for x in p.values())
    return labels,fields,mu,p,rule
