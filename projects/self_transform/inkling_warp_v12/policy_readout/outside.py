"""Two outside classifiers. Their data include all four literal answer templates."""
from __future__ import annotations
import hashlib,struct,math
import numpy as np

MAGIC=b'PC12'
HEADER=struct.Struct('<4sBBBB8s')
MODEL=bytes.fromhex('ddc09c8c476cdecd')
D=2304
N=4
PREFIX='fn count(a,b){'
SUM='return a+b;}'


def need(val,s):
    if not val:raise ValueError(s)


def sha(x):
    return hashlib.sha256(x).digest()


def assemble(left,right):
    if not left.startswith(PREFIX) or not right.endswith(SUM):
        raise ValueError('unavailable outside rule')
    return right[:-len(SUM)]+left[len(PREFIX):]


def dense(x,y):
    n=len(x)
    need(x.shape==(16,D) and len(y)==n and sorted(y)==[0]*4+[1]*4+[2]*4+[3]*4,'balance')
    mu=x.mean(0)
    u=x-mu
    gram=u@u.T
    ridge=.05*float(np.trace(gram))/n
    need(ridge>0 and np.isfinite(gram).all(),'rank')
    targets=np.eye(N)[y]-.25
    co=np.linalg.solve(gram+ridge*np.eye(n),targets).T@u
    need(co.shape==(4,D) and np.isfinite(co).all(),'fit')
    return mu,co,ridge


def quantize(w):
    sc=(w*w).mean(1,keepdims=True)**.5/4
    need(np.all(sc>0),'scale')
    def code(k):
        level=np.floor(np.abs(w)/k/2).clip(0,3)
        return (2*level+1)*np.where(w<0,-1,1)
    for _ in range(6):
        c=code(sc)
        sc=(w*c).sum(1,keepdims=True)/(c*c).sum(1,keepdims=True)
    sc=sc.astype('<f4')
    c=code(sc).astype('i4')
    bits=((c+7)//2).astype('u1').reshape(-1)
    packed=np.packbits(((bits[:,None]>>np.arange(3))&1).reshape(-1),bitorder='little')
    return sc.tobytes()+packed.tobytes(),(c*sc).astype('<f4')


def fit(corpus,answers,skill,precision):
    need(precision in (3,32) and skill in ('A','B'),'method')
    labels=sorted(set(answers))
    need(len(labels)==4,'answers')
    x=np.asarray(corpus,dtype='f8')
    mu,w,ridge=dense(x,[labels.index(k) for k in answers])
    if precision==3:raw,material=quantize(w)
    else:
        material=w.astype('<f4')
        raw=material.tobytes()
    intercept=(.25-material.astype('f8')@mu).astype('<f4')
    b=HEADER.pack(MAGIC,1,ord(skill),precision,4,MODEL)+intercept.tobytes()+raw
    for source in labels:
        text=source.encode('ascii')
        b+=struct.pack('<H',len(text))+text
    b+=sha(b)
    a,v,q,h=decode(b)
    need(labels==a and h==skill and v.tobytes()==material.tobytes() and
         q.tobytes()==intercept.tobytes(),'codec changed fit')
    return b,dict(penalty=ridge,parameters=material.size+intercept.size,
                  relative=float(np.linalg.norm(material-w)/np.linalg.norm(w)))


def decode(b):
    need(type(b)==bytes and len(b)>=64 and sha(b[:-32])==b[-32:],'digest')
    magic,fmt,kind,precision,n,pin=HEADER.unpack_from(b)
    need((magic,fmt,n,pin)==(MAGIC,1,N,MODEL) and kind in (65,66) and precision in (3,32),'model')
    pos=16
    bias=np.frombuffer(b,'<f4',4,pos).copy()
    pos+=16
    if precision==3:
        need(len(b)<=4092,'size')
        scale=np.frombuffer(b,'<f4',4,pos)[:,None]
        need((scale>0).all(),'scale')
        pos+=16
        nbits=D*4*3//8
        r=np.unpackbits(np.frombuffer(b,dtype='u1',count=nbits,offset=pos),bitorder='little')
        vals=(r[0::3]+2*r[1::3]+4*r[2::3]).astype('<f4').reshape(4,-1)
        w=(vals*2-7)*scale
        pos+=nbits
    else:
        w=np.frombuffer(b,'<f4',4*D,pos).copy().reshape(4,D)
        pos+=16*D
    need(np.isfinite(w).all() and np.isfinite(bias).all(),'nan')
    words=[]
    for _ in range(4):
        size=struct.unpack_from('<H',b,pos)[0]
        pos+=2
        raw=b[pos:pos+size].decode('ascii')
        pos+=size
        need(raw.startswith(PREFIX) and raw.endswith(SUM if kind==66 else '}'),'answer')
        words.append(raw)
    need(pos==len(b)-32 and sorted(set(words))==words,'noncanonical')
    return words,w,bias,chr(kind)


def predict(x,decoded):
    words,w,bias,skill=decoded
    need(x.ndim==2 and x.shape[1]==D and x.dtype==np.float32 and np.isfinite(x).all(),'features')
    p=x@w.T+bias
    need(np.isfinite(p).all(),'finite')
    return [words[j] for j in p.argmax(1)],p
