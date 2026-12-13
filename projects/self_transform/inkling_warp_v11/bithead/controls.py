"""Storage and scoring of the controls. Derived inference buffers are charged separately."""
import hashlib
import json
import math
import re
import struct
from collections import Counter

import numpy as np
import torch as t
import torch.nn.functional as F

from bitcode import D,K
from learn import capped

META=struct.Struct('<4sBBH24s')


def envelope(root,kind,rank,bits,raw):
    prefix=META.pack(kind,rank,bits,D,bytes.fromhex(root)[:24])
    return prefix+hashlib.sha256(prefix+raw).digest()+raw


def unpack(root,packet):
    kind,r,b,d,check=META.unpack_from(packet)
    if (d!=D or check!=bytes.fromhex(root)[:24]
            or packet[32:64]!=hashlib.sha256(packet[:32]+packet[64:]).digest()):
        raise ValueError('bad controls envelope')
    return kind,r,b,packet[64:]


def encode_factors(root,a,b,bits):
    r=a.shape[0]
    assert 0<r<=K and a.shape==(r,D) and b.shape==(K,r)
    # Two independent scales per bottleneck component. No padding or hidden dictionary.
    if bits in (16,32):
        typ=t.half if bits==16 else t.float
        raw=b''.join(q.to(typ).contiguous().numpy().tobytes() for q in (a,b.T))
    elif bits in (4,8):
        raw=b''
        limit=(1<<(bits-1))-1
        for mat in (a,b.T):
            scale=(mat.abs().amax(1)/limit).clamp_min(1e-30)
            codes=t.round(mat/scale[:,None]).clip(-limit,limit).to(t.int8)
            values=(codes+limit).contiguous().numpy().view(np.uint8).reshape(-1)
            if bits==4:
                values=values[::2]+(values[1::2]<<4)
            raw+=scale.numpy().tobytes()+values.tobytes()
    else:
        raise ValueError('unsupported width')
    return envelope(root,b'LR01',r,bits,raw)


def factors(root,packet):
    kind,r,bits,raw=unpack(root,packet)
    if kind!=b'LR01' or not 0<r<=K or bits not in (4,8,16,32):
        raise ValueError('LoRA metadata')
    arrays=[]
    off=0
    for dim in D,K:
        if bits>=16:
            typ=t.half if bits==16 else t.float
            mat=t.frombuffer(bytearray(raw),count=r*dim,offset=off,dtype=typ).reshape(r,dim).float()
        else:
            scale=t.frombuffer(bytearray(raw),count=r,offset=off,dtype=t.float)
            off+=4*r
            v=np.frombuffer(raw,offset=off,count=r*dim*bits//8,dtype=np.uint8)
            if bits==4:
                v=np.stack((v&15,v>>4),-1)
            if not (scale>0).all() or np.any(v==(1<<bits)-1):
                raise ValueError('invalid codes')
            mat=(t.tensor(v,dtype=t.float).reshape(r,dim)-((1<<(bits-1))-1))*scale[:,None]
        off+=r*dim*bits//8
        if not t.isfinite(mat).all():
            raise ValueError('factor overflow')
        arrays.append(mat)
    if off!=len(raw):
        raise ValueError('extra bytes')
    return arrays[0],arrays[1].T.contiguous()


def encode_classifier(root,weight,bias=None):
    if bias is None:
        return envelope(root,b'BIN1',K,1,np.packbits((weight<0).numpy(),bitorder='little').tobytes())
    return envelope(root,b'RD01',K,32,t.cat([weight.float(),bias.float()[:,None]],1).numpy().tobytes())


def encode_examples(root,h,y,n):
    assert len(h)==len(y)==512 and n in (0,1,4,8)
    return envelope(root,b'NN01',n,32,h.float().numpy().tobytes()+y.to(t.uint8).numpy().tobytes())


def load_model(root,payload,w):
    """Return prediction callable over hidden vectors and the bytes of decoded task tensors."""
    kind,r,b,raw=unpack(root,payload)
    if kind==b'LR01':
        a,right=factors(root,payload)
        return (lambda h:capped((h@w.T)+((h@a.T)@right.T))), (a.numel()+right.numel())*4
    if kind==b'BIN1':
        signs=t.tensor(np.unpackbits(np.frombuffer(raw,dtype=np.uint8),bitorder='little'),dtype=t.float)
        mat=1.-2*signs.reshape(K,D)
        # Raw argmax, no saturation. This is an external one-bit classifier.
        return lambda h:h@mat.T,mat.numel()*4
    if kind==b'RD01':
        mat=t.frombuffer(bytearray(raw),dtype=t.float).reshape(K,D+1)
        return lambda h:h@mat[:,:-1].T+mat[:,-1],mat.numel()*4
    if kind==b'NN01':
        f=t.frombuffer(bytearray(raw[:-512]),dtype=t.float).reshape(512,D)
        labels=t.frombuffer(bytearray(raw[-512:]),dtype=t.uint8).long()
        center=f.mean(0)
        f=F.normalize(f-center)
        if r==0:
            directions=F.normalize((F.one_hot(labels,K).float().T@f))
            return lambda h:(h-center)@directions.T,(center.numel()+directions.numel())*4
        def nearest(h):
            sims=F.normalize(h-center)@f.T
            top=sims.topk(r,dim=1)
            weights=t.softmax(top.values*20,1)
            return t.zeros((len(h),K)).scatter_add_(1,labels[top.indices],weights)
        return nearest,(f.numel()+D)*4+len(f)*8
    raise ValueError('unknown format')


def text_model(texts,labels,n):
    # Physical representation is the source plus class codes. Rebuilt dictionary
    # is workspace, not free at serving time.
    return json.dumps([n,texts,labels.tolist()],separators=(',',':'),ensure_ascii=False).encode()


def load_text(payload):
    n,texts,labels=json.loads(payload)
    def tokens(text):
        words=re.findall(r'\w+',text.casefold())
        return Counter(words+[a+' '+b for a,b in zip(words,words[1:])])
    bags=list(map(tokens,texts))
    freq=Counter(k for bag in bags for k in bag)
    def vector(bag):
        v={k:(1+math.log(t))*math.log(1+(1+len(bags))/(1+freq[k]))
           for k,t in bag.items() if k in freq}
        norm=sum(f*f for f in v.values())**.5 or 1.
        return {k:f/norm for k,f in v.items()}
    refs=list(map(vector,bags))
    def predict(batch):
        out=[]
        for text in batch:
            q=vector(tokens(text))
            scores=[sum(x.get(k,0.)*v for k,v in q.items()) for x in refs]
            votes=[0.]*K
            for j in sorted(range(len(scores)),key=lambda i:-scores[i])[:n]:
                votes[labels[j]]+=scores[j]**2
            out.append(votes)
        return t.tensor(out)
    return predict
