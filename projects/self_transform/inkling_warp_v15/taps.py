"""Two packed sign directions per operation and per field, shared across word positions."""
import json
from hashlib import sha256
from pathlib import Path
import struct
import sys

import numpy as np
import torch as t
from desks import DESKS,inputs,key
from field_data import states
from ranges import decode,packed,infer

D=2304
Q=D//8
HEADER=struct.Struct('<4sHHI')
RULES=('local','weight','response')


def fp(a):
    return np.asarray(a,dtype='<f2').tobytes()


def center(mu):
    blocks=mu.reshape(-1,32)
    s=np.maximum(np.abs(blocks).max(axis=1)/7,1e-6).astype('<f2')
    q=np.rint(blocks/s[:,None]).clip(-7,7).astype('i2')+7
    return fp(s)+(q[:,::2]*16+q[:,1::2]).astype('u1').tobytes()


def restore(src):
    n=2*D//32
    scale=np.frombuffer(src,dtype='<f2',count=n).astype('f')
    a=np.frombuffer(src,dtype='u1',offset=n*2).reshape(n,16)
    q=np.stack([a//16,a%16],-1).astype('f').reshape(n,32)-7
    return t.tensor((q*scale[:,None]).reshape(2,D))


def design(train,h,mu):
    z=packed(train,h,mu)[0]
    return z['words'].numpy().astype('d'),z['action'].numpy().reshape(-1,D).astype('d')


def project(w,k,x,y,gram):
    """Minimize ||X B C - Y||^2 with B in {-1,1}, shared by all columns of W."""
    init=w if x is None else y
    assert 1<=k<=w.shape[1]
    v=np.linalg.svd(init,full_matrices=len(init)<k)[2]
    b=np.where(w@v[:k].T<0,-1.,1.)
    if x is None:
        return b,np.linalg.lstsq(b,w,rcond=1e-10)[0]
    # Pick one exact coordinate improvement per inner step. Refitting C cannot raise loss.
    diag=np.einsum('ij,ij->j',x,x)
    previous=np.inf
    xb=x@b
    for outer in range(5):
        c=np.linalg.lstsq(xb,y,rcond=1e-10)[0]
        err=xb@c-y
        now=(err*err).sum()
        assert now<=previous+max(1.,now)*1e-8
        previous=now
        if outer==4:break
        for j in range(k):
            v=c[j]
            length=float(v@v)
            if length<1e-24:continue
            diff=x.T@(err@v)
            for _ in range(96):
                gain=b[:,j]*diff-diag*length
                i=int(gain.argmax())
                if gain[i]<=1e-12:break
                b[i,j]*=-1
                step=2*b[i,j]
                diff+=step*length*gram[i]
                xb[:,j]+=step*x[:,i]
            err=xb@c-y
    assert np.max(np.abs(xb-x@b))<1e-9
    return b,c


def encode_sign(w,k,pair=None):
    x,y,gram=pair if pair is not None else (None,None,None)
    b,c=project(w,k,x,None if y is None else y@w,gram)
    return np.packbits(b.T<0,axis=1,bitorder='little').tobytes()+fp(c)


def narrow(p,keys,names,local,d):
    labels=DESKS[d].split()
    fields=sorted({k for r in local for k,v in r['args']})
    a=[keys.index(j) for j in labels]
    l=[names.index(j) for j in fields]
    j=[0]+[1+i for i in l]
    z=p['read'].reshape(D,5,-1)
    return labels,fields,dict(choose=p['choose'][:,a].clone(),read=z[:,:,j].flatten(1).clone(),
        length=p['length'][:,j],bias=p['bias'][j],bind=p['bind'][a][:,l],count=p['count'])


def pack(local,prior,center_bytes):
    labels,fields,p=local
    n,m=len(labels),len(fields)
    names=json.dumps([labels,fields],separators=(',',':')).encode()
    raw=HEADER.pack(b'RNG1',n,m,len(names))+names+center_bytes
    for v in ('length','bias','bind','count'):raw+=fp(p[v])
    for j in range(n):raw+=prior['action',labels[j]]
    for k in ['']+fields:raw+=prior['role',k]
    blob=raw+sha256(raw).digest()
    assert len(blob)<=16384
    return blob


def unpack(blob):
    raw=blob[:-32]
    assert len(blob)<=16384 and sha256(raw).digest()==blob[-32:]
    magic,n,m,na=HEADER.unpack(raw[:HEADER.size])
    assert magic==b'RNG1'
    offset=HEADER.size
    def take(length):
        nonlocal offset
        out=raw[offset:offset+length]
        offset+=length
        assert len(out)==length
        return out
    def read(*shape):
        size=int(np.prod(shape))
        return np.frombuffer(take(2*size),dtype='<f2').reshape(shape).astype('f')
    def decode_sign(k,w):
        b=np.unpackbits(np.frombuffer(take(Q*k),dtype='u1'),bitorder='little').reshape(k,D)
        return (1.-2.*b.T.astype('f'))@read(k,w)
    labels,fields=json.loads(take(na))
    assert (n,m)==(len(labels),len(fields))
    mu=restore(take(2592))
    p=dict(length=read(8,m+1),bias=read(m+1),bind=read(n,m),count=read(4))
    p['choose']=np.stack([decode_sign(2,2).T.reshape(-1) for _ in labels],1)
    p['read']=np.stack([decode_sign(k,5) for k in [5]+[2]*m],2).reshape(D,-1)
    assert offset==len(raw)
    p={k:t.from_numpy(a.copy()) for k,a in p.items()}
    assert all(t.isfinite(w).all() for w in [mu,*p.values()])
    return mu,p,labels,fields


def compile_all(folder,hidden,teacher,output):
    meta=json.loads((teacher/'summary.json').read_bytes())[1]
    assert meta['sha']=='4eb7b46bed666a301e67457e2c49a2ceaddd9415601873058ce8d810ed0c0d1d'
    mu,p,keys,names,paired=decode((teacher/meta['sha']).read_bytes(),meta)
    assert paired==.5
    tasks=list(inputs(folder))
    h=states(folder,hidden)
    train=[(d,r) for d,f,v,dev in tasks for r in f+v]
    means=center(mu.numpy())
    assert len(means)==2592
    y,ay=design(train,h,mu)
    x,ax=design(train,h,restore(means))
    action=(ax,ay,ax.T@ax)
    role=(x,y,x.T@x)
    output.mkdir()
    book={}
    for rule in ('weight','response'):
        prior={}
        read=p['read'].numpy().astype('d').reshape(D,5,-1)
        choose=p['choose'].numpy().astype('d').reshape(2,D,-1)
        for i,k in enumerate(keys):
            prior['action',k]=encode_sign(choose[:,:,i].T,2,action if rule=='response' else None)
        for i,k in enumerate(['']+names):
            prior['role',k]=encode_sign(read[:,:,i],2 if i else 5,role if rule=='response' else None)
        for d,f,v,_ in tasks:
            compact=pack(narrow(p,keys,names,f+v,d),prior,means)
            name=d+'-'+rule
            sha=sha256(compact).hexdigest()
            (output/sha).write_bytes(compact)
            book[name]=[sha,len(compact)]
    (output/'summary.json').write_text(json.dumps(book))
    return book


def evaluate(folder,hidden,teacher,output):
    meta=json.loads((teacher/'summary.json').read_bytes())[1]
    assert meta['sha']=='4eb7b46bed666a301e67457e2c49a2ceaddd9415601873058ce8d810ed0c0d1d'
    mu,params,keys,names,paired=decode((teacher/meta['sha']).read_bytes(),meta)
    tasks=list(inputs(folder))
    h=states(folder,hidden)
    truth={r['case']:r for r in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    book=json.loads((output/'summary.json').read_bytes())
    results=[]
    for rule in RULES:
        for d,f,v,dev in tasks:
            if rule=='local':
                labels,fields,p=narrow(params,keys,names,f+v,d)
                mean=mu
                cost=sum(x.numel()*4 for x in (mu,*p.values()))
                digest=None
            else:
                digest,cost=book[d+'-'+rule]
                blob=(output/digest).read_bytes()
                assert len(blob)==cost and sha256(blob).hexdigest()==digest
                mean,p,labels,fields=unpack(blob)
            assert labels==DESKS[d].split()
            items=[(d,r) for r in dev]
            data=packed(items,h,mean)[0]
            got=infer(data,items,p,labels,fields,paired)
            grades=[]
            for r,(a,b) in zip(dev,got,strict=True):
                q=truth[r['case']]
                assert a in labels and 1<=len(b)<=4 and all(k in fields and w in r['text'] for k,w in b)
                grades.append([key(r['case']),int(a==q['action']),int(b==q['args']),key([a,b])])
            results.append(dict(rule=rule,desk=d,bytes=cost,sha=digest,grades=grades))
    return results


if __name__=='__main__':
    t.set_num_threads(1)
    op={'train':compile_all,'grade':evaluate}[sys.argv[1]]
    folder,hidden,output,teacher=map(Path,sys.argv[2:])
    print(json.dumps(op(folder,hidden,teacher,output),separators=(',',':'),sort_keys=True))
