"""Native BF16 codebooks, training representation and lossless wire protocol."""
import hashlib
import struct
from functools import lru_cache

import numpy as np
from shell import TOP,WIDTH,need,fp
from carrier import convert,spread,collect

NATIVE=('phase','fixed','square','levels','triple')
EXTRA=('axes','sparse')
ARMS=NATIVE+EXTRA
HEADER=struct.Struct('<4sBBHHH20s')
SEEDS=((0,1,2),(0,1,3),(0,1,5),(0,2,5))
SLOTS=WIDTH//8
LIM=1<<22


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stride(name):
    need(name in ARMS)
    return 8 if name in ('triple','sparse') else 2


def header(root,ids,name):
    need(name in ARMS and 1<=len(set(ids))==len(ids)<=64 and all(0<=j<200058 for j in ids))
    pin=bytes.fromhex(root)
    need(len(pin)==32)
    tag=hashlib.sha256(b'Inkling-2-Mini/lm_head.weight/P0'+pin+np.array(ids,'<u4').tobytes()).digest()[:20]
    return HEADER.pack(b'PT01',1,ARMS.index(name),len(ids),WIDTH,stride(name),tag)


def pack(root,ids,name,codes):
    b=stride(name)
    need(codes.shape==(len(ids),WIDTH//b) and codes.dtype==np.uint8)
    if b==2:
        need(int(codes.max())<4)
        codes=(codes.reshape(len(ids),SLOTS,4)@np.array([1,4,16,64],dtype='u1'))
    return wrap(root,ids,name,codes.tobytes())


def wrap(root,ids,name,body):
    need(type(body)==bytes and len(body)==len(ids)*SLOTS)
    h=header(root,ids,name)
    return h+hashlib.sha256(h+body).digest()+body


def body_of(root,ids,name,wire):
    need(type(wire)==bytes and wire==wrap(root,ids,name,wire[64:]),'packet')
    return np.frombuffer(wire,offset=64,dtype='u1').reshape(len(ids),SLOTS)


def unpack(root,ids,name,wire):
    data=body_of(root,ids,name,wire)
    if stride(name)==2:
        return ((data[...,None]>>np.array([0,2,4,6],'u1'))&3).reshape(len(ids),-1)
    return data


def placement(j):
    return tuple(sorted((x+j%8)%8 for x in SEEDS[j//8]))


def parity(p):
    return sum(a>b for i,a in enumerate(p) for b in p[i+1:])%2


@lru_cache(None)
def perms():
    # Rows index commands. Gather the canonical vector in this order, then flip signs.
    maps=np.empty((256,8),dtype='u1')
    flips=np.zeros((256,8),dtype='<u2')
    for j in range(256):
        pos=placement(j//8)
        order=pos+tuple(i for i in range(8) if i not in pos)
        maps[j]=np.argsort(order)
        for k,i in enumerate(pos):
            flips[j,i]=((j>>k)&1)<<15
        flips[j,order[3]]=(((j&7).bit_count()%2) ^ parity(order))<<15
    need(len({placement(j) for j in range(32)})==32)
    need(np.all((maps<3).sum(0)==96))
    maps.flags.writeable=False
    flips.flags.writeable=False
    return maps,flips


def turn_recipe(k):
    """Factor a signed permutation into z -> i*z and z -> -z on two wires."""
    need(0<=k<256)
    target,neg=perms()
    q=list(range(8))
    sign=[0]*8
    steps=[]
    for i in range(8):
        j=q.index(int(target[k,i]))
        if i!=j:
            steps.append((i,j,1))
            q[i],q[j]=q[j],q[i]
            sign[i],sign[j]=1-sign[j],sign[i]
    remaining=[i for i in range(8) if sign[i]!=neg[k,i]>>15]
    need(len(remaining)%2==0)
    for a,b in zip(remaining[::2],remaining[1::2]):
        steps.append((a,b,2))
    return tuple(steps)


def split(states):
    """Repack four 22-bit addresses into 3 x 6 and 5 x 14 bits, low bits first."""
    need(states.ndim==2 and states.shape[1]==WIDTH//2 and states.dtype==np.uint32 and states.max()<LIM)
    q=states.reshape(len(states),SLOTS,4).astype(np.uint64)
    data=[]
    offset=0
    for b in [6]*3+[14]*5:
        i,r=divmod(offset,22)
        v=q[...,i]>>r
        if r+b>22:
            v=v | (q[...,i+1]<<(22-r))
        data.append((v&((1<<b)-1)).astype('<u2'))
        offset+=b
    return np.stack(data,axis=-1)


def high(states):
    p=split(states)
    p[:,:,:3]=TOP-1-p[:,:,:3]
    rest=p[:,:,3:]
    rest[:]=(rest&8191)|((rest>>13)<<15)
    return p


def encode(orbit,states,cmd,name):
    n=len(states);b=stride(name)
    need(states.shape==(n,WIDTH//2) and states.dtype==np.uint32 and states.max()<LIM)
    need(cmd.shape==(n,WIDTH//b) and cmd.dtype==np.uint8 and int(cmd.max())<1<<b)
    if name=='triple':
        m,s=perms()
        v=np.take_along_axis(high(states),m[cmd],axis=-1)^s[cmd]
    elif name=='levels':
        u=(TOP-1-(states&255)-((cmd.astype('<u2')>>1)<<8))|((cmd.astype('<u2')&1)<<15)
        v=np.stack([u,(states>>8&8191)|((states>>21)<<15)],axis=-1)
    else:
        mode={'phase':'phase','square':'scalar','fixed':'sign'}[name]
        v=orbit.encode(states,cmd,mode)
    return v.reshape(n,WIDTH).astype('<u2',copy=False)


def external(cmd,name):
    need(name in EXTRA and cmd.dtype==np.uint8)
    if name=='axes':
        need(cmd.max()<4)
        rows=np.array([[1,0],[0,1],[-1,0],[0,-1]],'<f4')[cmd]
    else:
        m,s=perms()
        rows=((m[cmd]<3)*(1.-2.*(s[cmd]>>15))).astype('<f4')
    return rows.reshape(len(cmd),WIDTH)/256.


def book(orbit,states,name):
    n=len(states);b=stride(name)
    if name=='triple':
        p=high(states)
        m,s=perms()
        out=np.empty((n,SLOTS,256,8),'<f4')
        for k in range(256):
            out[:,:,k]=fp(p[:,:,m[k]]^s[k])
    elif name in EXTRA:
        idx=np.arange(1<<b,dtype='u1')
        idx=np.tile(idx[:,None],(1,WIDTH//b))
        points=external(idx,name)[:,:b]
        out=np.broadcast_to(points,(n,WIDTH//b,len(idx),b))
    else:
        out=np.stack([fp(encode(orbit,states,np.full(states.shape,k,'u1'),name))
                      .reshape(n,-1,b) for k in range(1<<b)],axis=2)
    return out


def states_of(rows):
    data,sizes=convert(rows)
    s=spread(data)
    back=collect(s)
    w,n=convert(back,True)
    need(np.array_equal(w,rows) and np.array_equal(sizes,n) and np.array_equal(data,back))
    return s
