"""One bit per output coordinate and one gain per call. First eight observations only."""
from hashlib import sha256
import math
import struct
import torch as t

SHAPE=(3072,1024,1024)
KINDS=('sign','spread','walsh','random')
TRACE=tuple(range(6))+tuple(range(6,18))*3+tuple(range(18,24))


def signed(x):
    return t.where(x>=0,1.,-1.).double()


def had(x):
    """Orthogonal mixing on independent groups of 1,024 output coordinates."""
    u=x.reshape(-1,1024)
    j=1
    while j<1024:
        a,b=u.reshape(len(u),-1,2,j).unbind(2)
        u=t.stack([a+b,a-b],2)
        j*=2
    return u.reshape(x.shape)/32


def rademacher(f,i,n):
    k=151932+128*f+i
    m=bytes.fromhex(''.join(sha256(struct.pack('<II',k,j)).hexdigest() for j in range(n//256)))
    return unpack(m)


def unpack(data):
    return t.tensor([1. if byte>>k&1 else -1. for byte in data for k in range(8)],dtype=t.float64)


def pack(x):
    if not bool((x.abs()==1).all()):raise ValueError('non-binary coordinate')
    b=t.tensor([1<<k for k in range(8)])
    return bytes(((x>0).to(t.long).reshape(-1,8)@b).tolist())


def walsh(y):
    n=y.shape[1]
    size=1<<(n-1).bit_length()
    u=t.nn.functional.pad(y,(0,size-n))
    j=1
    while j<size:
        a,b=u.reshape(len(y),-1,2,j).unbind(2)
        u=t.stack([a+b,a-b],2)
        j*=2
    index=int(u.reshape(len(y),size).square().sum(0).argmax())
    return t.tensor([1-2*((index&k).bit_count()%2) for k in range(n)],dtype=t.float64)


def as_axis(letters,mode,f,i):
    if mode=='spread':return had(letters)*rademacher(f,i,len(letters))
    return letters


def encode(y,mode):
    body=bytearray(struct.pack('<4sBBH',b'SD15',KINDS.index(mode),3,48))
    for f,n in enumerate(SHAPE):
        if tuple(y[f].shape)!=(8,48,n):raise ValueError('fit rows')
        avg=y[f].double().mean(0)
        gains=t.zeros(48,dtype=t.float64)
        for i in range(24):
            places=[j for j,k in enumerate(TRACE) if k==i]
            x=avg[places]
            # Equal weights per call. The small Gram matrix has one or three rows.
            _,vec=t.linalg.eigh(x@x.T)
            u=vec[:,-1]@x
            if u[int(u.abs().argmax())]<0:u=-u
            if mode=='spread':signs=signed(had(u*rademacher(f,i,n)))
            elif mode=='walsh':signs=walsh(x)
            elif mode=='random':signs=rademacher(f,i,n)
            else:signs=signed(u)
            body+=pack(signs)
            direction=as_axis(signs,mode,f,i)
            gains[places]=(x@direction)/n
        body+=struct.pack('<48f',*gains.tolist())
    return bytes(body)+sha256(body).digest()


def decode(p):
    if len(p)!=15976 or sha256(p[:-32]).digest()!=p[-32:]:raise ValueError('packet')
    tag,k,count,slots=struct.unpack_from('<4sBBH',p)
    if (tag,count,slots)!=(b'SD15',3,48) or k>=len(KINDS):raise ValueError('signature')
    pos=8
    values=[]
    for f,n in enumerate(SHAPE):
        directions=[]
        for i in range(24):
            q=unpack(p[pos:pos+n//8])
            pos+=n//8
            if KINDS[k]=='random' and not t.equal(q,rademacher(f,i,n)):raise ValueError('seed')
            directions.append(as_axis(q,KINDS[k],f,i))
        gains=struct.unpack_from('<48f',p,pos)
        pos+=192
        if not all(map(math.isfinite,gains)):raise ValueError('gain')
        values.append(t.stack([v*directions[i] for v,i in zip(gains,TRACE,strict=True)]).float())
    if pos+32!=len(p) or not all(t.isfinite(x).all() for x in values):raise ValueError('length or range')
    return values


def projection(y,d):
    """Reduction in second-half squared error from one constant displacement per visit."""
    if not len(y)==len(d)==3:raise ValueError('families')
    return [dict(den=float(x.double().square().sum()),err=float((x.double()-w.double()).square().sum()))
            for x,w in zip(y,d,strict=True)]

# The selection operates over every site and visit. Three-byte addresses, binary16 values.
EXTRA=('entries','hadamard')
COUNT=3187


def encode_sparse(y,mode):
    if [tuple(x.shape) for x in y]!=[(8,48,n) for n in SHAPE]:raise ValueError('shape')
    avg=t.cat([x.double().mean(0).flatten() for x in y])
    a=had(avg) if mode=='hadamard' else avg
    ix=t.argsort(a.abs(),descending=True,stable=True)[:COUNT].sort().values
    body=bytearray(struct.pack('<4sBBH',b'SS15',EXTRA.index(mode),3,COUNT))
    for i in ix.tolist():
        body+=i.to_bytes(3,'little')+struct.pack('<e',float(a[i]))
    return bytes(body)+sha256(body).digest()


def decode_sparse(p):
    if len(p)!=40+5*COUNT or sha256(p[:-32]).digest()!=p[-32:]:raise ValueError('packet')
    tag,k,n,num=struct.unpack_from('<4sBBH',p)
    if tag!=b'SS15' or k>=len(EXTRA) or n!=3 or num!=COUNT:raise ValueError('signature')
    a=t.zeros(48*sum(SHAPE),dtype=t.float64)
    last=-1
    for start in range(8,len(p)-32,5):
        addr=int.from_bytes(p[start:start+3],'little')
        val=struct.unpack_from('<e',p,start+3)[0]
        if not last<addr<len(a) or not math.isfinite(val):raise ValueError('entry')
        a[addr]=val
        last=addr
    if EXTRA[k]=='hadamard':a=had(a)
    return [v.reshape(48,h) for h,v in zip(SHAPE,a.float().split([48*w for w in SHAPE]),strict=True)]
