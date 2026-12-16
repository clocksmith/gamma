"""Packed pass-by-pass templates. Eight-bit QKV and five-bit global/local query and output."""
from hashlib import sha256
import struct
import numpy as np
import torch as t
from mask import check
from common import raw,NAMES
from mediation import TRACE

OUT='self_attn.o_proj.linear.weight'
SHAPE={NAMES[0]:(3072,2304),NAMES[1]:(1024,2304),NAMES[2]:(1024,2304),OUT:(2304,3072)}
KINDS={'standard':(8,1),'address':(5,1),'stages':(5,4),'regular':(8,4)}
HEADER=struct.Struct('<4sBBBBI')


def plans(kind):
    bits,stages=KINDS[kind]
    keys=NAMES[:3] if bits==8 else (NAMES[0],OUT)
    shapes=[SHAPE[name] for name in keys]*(1 if bits==8 else 2)
    steps=[(i,k,j+(2 if bits==5 and i%6==5 else 0)) for i in TRACE for j,k in enumerate(keys)]
    return shapes,steps


def pack(kind,schema,pairs,gains):
    shapes,steps=plans(kind)
    bits,phases=KINDS[kind]
    check(tuple(gains.shape)==(phases,len(steps)) and bool(t.isfinite(gains).all()),'pass gains')
    check(shapes==[tuple(x.numel() for x in pair) for pair in pairs],'pairs')
    factors=t.cat([q for p in pairs for q in p])
    check(t.isfinite(factors).all(),'template')
    mid=1<<(bits-1)
    codes=factors.detach().round().clamp(1-mid,mid-1).to(t.int16).numpy()+mid
    packed=np.packbits(((codes[:,None]>>np.arange(bits))&1).astype(np.uint8),bitorder='little')
    b=HEADER.pack(b'PTR1',list(KINDS).index(kind),bits,phases,48,len(schema))+schema+packed.tobytes()
    b+=bytes(raw(gains.contiguous()))
    check(len(b)+32<=16384,'bytes')
    return b+sha256(b).digest()


def unpack(kind,schema,packet):
    bits,phases=KINDS[kind]
    shapes,steps=plans(kind)
    n=sum(sum(x) for x in shapes)
    start=HEADER.size+len(schema)
    stop=start+n*bits//8
    check(len(packet)==stop+4*phases*len(steps)+32,'length')
    a=np.frombuffer(packet[start:stop],dtype='u1')
    x=np.unpackbits(a,bitorder='little').reshape(n,bits)
    vec=t.tensor(x@(1<<np.arange(bits))-(1<<(bits-1)),dtype=t.float32)
    data=[]
    for r,c in shapes:
        data.append((vec[:r],vec[r:r+c]))
        vec=vec[r+c:]
    g=t.frombuffer(bytearray(packet[stop:-32]),dtype=t.float32).view(phases,-1)
    check(pack(kind,schema,data,g)==packet,'repack')
    return data,g


class Fit:
    def __init__(self,run,schema,kind,seed):
        shapes,steps=plans(kind)
        bits,phases=KINDS[kind]
        gen=t.Generator().manual_seed(seed)
        self.schema,self.kind=schema,kind
        self.limit=(1<<(bits-1))-1
        s=(self.limit+1)/4
        def factor(n):return (s*t.randn(n,generator=gen)).round().clamp(-self.limit,self.limit).requires_grad_()
        self.pairs=[(factor(r),factor(c)) for r,c in shapes]
        self.params=[q for pair in self.pairs for q in pair]
        sd={(i,k):float(run.model.layers[i][k].std()) for i,k in set((i,k) for i,k,j in steps)}
        norms=[float(a.detach().square().mean().sqrt()*b.detach().square().mean().sqrt()) for a,b in self.pairs]
        self.unit=t.tensor([.01*sd[i,k]/norms[j] for i,k,j in steps])
        self.gain=t.zeros(phases,len(steps),requires_grad=True)
        self.opt=t.optim.Adam([dict(params=self.params,lr=.06*s),dict(params=[self.gain],lr=.12)],
                              eps=1e-9,foreach=False)

    @t.no_grad()
    def bytes(self):
        return pack(self.kind,self.schema,self.pairs,self.gain*self.unit)

    @t.enable_grad()
    def use(self,b):
        pairs,g=unpack(self.kind,self.schema,b)
        a=[tuple(x+(q-q.detach()) for x,q in zip(stored,live,strict=True))
           for stored,live in zip(pairs,self.pairs,strict=True)]
        return a,g+self.unit*(self.gain-self.gain.detach())

    @t.no_grad()
    def update(self):
        norm=float(t.nn.utils.clip_grad_norm_(self.params+[self.gain],1.,error_if_nonfinite=True))
        check(norm>0 and float(self.gain.grad.norm())>0,'zero gradient')
        self.opt.step()
        self.gain.clamp_(-4,4)
        for p in self.params:p.clamp_(-self.limit,self.limit)
        return norm
