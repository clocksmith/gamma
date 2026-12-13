"""CPU reference for dense reversible integer programs in Inkling's two o_proj slots.

A WH01 program is trained independently. An I801 program only deploys an
already-trained LoRA. No prompt, activations, adapter or replay on inverse.
"""
from dataclasses import dataclass
from functools import lru_cache
import struct,hashlib,math,threading
import torch as t
from precision import Q16
from batches import SITES,WEIGHT
H,W,N=2304,3072,4096
R=4
PART=64
HEADER=struct.Struct('<4sBBBBHHHHQQ')
assert HEADER.size==32 and SITES==(17,23)
DOMAIN=b'Inkling v11 Q16 row code add\x00'+b''.join(map(bytes.fromhex,Q16))
SEED=0x4bde51c39112d787
SIZES=(512,1024,2048)
def need(ok,msg):
    if not ok:raise ValueError(msg)

def view(x):
    need(x.device.type=='cpu' and x.is_contiguous(),'noncanonical bytes')
    return memoryview(x.detach().numpy()).cast('B')
def sha(*items):
    h=hashlib.sha256()
    for x in items:h.update(view(x) if isinstance(x,t.Tensor) else x)
    return h.hexdigest()
def seal(magic,shift,k,seed,body):
    head=HEADER.pack(magic,1,shift,*SITES,H,W,N,k,seed,len(body))
    payload=head+body
    return payload+hashlib.sha256(DOMAIN+payload).digest()
def decode(packet):
    need(type(packet) is bytes and len(packet)>=64,'expected immutable bytes')
    magic,ver,shift,s1,s2,h,w,n,k,seed,length=HEADER.unpack_from(packet)
    need((ver,s1,s2,h,w,n,length)==(1,*SITES,H,W,N,len(packet)-64),'bad fields')
    need(packet[-32:]==hashlib.sha256(DOMAIN+packet[:-32]).digest(),'bad digest')
    data=memoryview(bytearray(packet[32:-32]))
    if magic==b'WH01':
        need(len(packet) in SIZES and k*4==length and shift==6 and seed==SEED,'bad Walsh program')
        return {s:Walsh(s,a) for s,a in zip(SITES,t.frombuffer(data,dtype=t.int16).view(2,k),strict=True)}
    need(magic==b'I801' and shift==22 and k==R and seed==0 and length==2*R*(H+W+4),'bad rank program')
    out={}
    for j,s in enumerate(SITES):
        start=j*length//2
        mul=t.frombuffer(data,dtype=t.int32,count=R,offset=start)
        need(bool((mul>=0).all()),'bad rank multiplier')
        u=t.frombuffer(data,dtype=t.int8,count=H*R,offset=start+4*R).view(H,R)
        v=t.frombuffer(data,dtype=t.int8,count=W*R,offset=start+4*R+H*R).view(R,W)
        need(int(t.minimum(u.min(),v.min()))>-128,'asymmetric value')
        out[s]=IntegerRank(u,v,mul)
    return out

def nearest(a):
    return t.sign(a)*t.floor(a.abs()+.5)
def fixed(a,n):
    return a.sign()*((a.abs()+(1<<(n-1)))>>n)

def fwht(x):
    """Unnormalized symmetric Walsh transform in binary dot-product order."""
    size=x.numel()
    need(x.ndim==1 and 0<size and not size&(size-1),'non-power-of-two')
    x=x.contiguous()
    m=1
    while m<size:
        a,b=x.view(-1,2,m).unbind(1)
        x=t.stack((a+b,a-b),dim=1).flatten()
        m*=2
    return x

@lru_cache(maxsize=2)
def design(site):
    """Constant public design. No learned vectors or sample-dependent selection."""
    need(site in SITES,'site')
    raw=bytearray(hashlib.shake_256(b'WH01'+struct.pack('<QB',SEED,site)).digest(3*8*N+H+W))
    # Signed little-endian keys. Stable sort resolves the unlikely event of a tie.
    rows,cols,freq=t.argsort(t.frombuffer(raw,dtype=t.int64,count=3*N).view(3,N),dim=1,stable=True)
    rx,cx=(2*(t.frombuffer(raw,dtype=t.int8,offset=3*8*N)&1)-1).to(t.int32).split([H,W])
    return rows[:H].to(t.int32).clone(),cols[:W].to(t.int32).clone(),rx,cx,freq.clone()
def geometry(site,lo,hi):
    rows,cols,rx,cx,_=design(site)
    return rows[lo:hi,None]^cols[None,:],rx[lo:hi,None]*cx[None,:]
def coefficients(size):
    need(size in SIZES,'budget')
    return (size-64)//4

def walsh_packet(values,size):
    k=coefficients(size)
    body=[]
    for s in SITES:
        v=values[s]
        need(v.shape==(k,) and t.isfinite(v).all(),'coefficient shape or value')
        q=nearest(v.detach().double()*64)
        need(q.min()>=-32768 and q.max()<=32767,'coefficient overflow')
        body.append(bytes(view(q.to(t.int16))))
    return seal(b'WH01',6,k,SEED,b''.join(body))

def spectrum(site,v):
    x=t.zeros(N,dtype=v.dtype)
    x[design(site)[4][:v.numel()]]=v
    return fwht(x)
class Walsh:
    def __init__(self,site,codes):
        # Up to 496 terms of magnitude 32768, safely inside signed int32.
        self.s=site
        self.table=fixed(spectrum(site,codes.int()),6)
    def section(self,lo,hi):
        idx,sgn=geometry(self.s,lo,hi)
        return sgn*self.table[idx]
def sections():
    for lo in range(0,H,PART):yield lo,min(lo+PART,H)
def pullback(site,g,scale,k):
    """Derivative of the real extension before either rounding step."""
    y=t.zeros(N,dtype=t.float64)
    for lo,hi in sections():
        idx,sgn=geometry(site,lo,hi)
        t.index_add(y,0,idx.long().flatten(),(g[lo:hi].double()*scale[lo:hi]*sgn).flatten(),out=y)
    return fwht(y)[design(site)[4][:k]]

def byte_axis(x,axis):
    scale=x.abs().amax(axis,keepdim=True)/127
    q=nearest(x/t.where(scale>0,scale,1.))
    need(t.isfinite(q).all() and q.abs().max()<=127,'nonfinite factor')
    return q.to(t.int8).contiguous(),scale.flatten()

def rank_packet(params,scales):
    chunks=[]
    for s in SITES:
        a,b=params[s]
        need(a.shape==(R,W) and b.shape==(H,R) and scales[s].shape==(H,1),'wrong factors')
        need(t.isfinite(scales[s]).all() and scales[s].min()>0,'wrong scales')
        u,p=byte_axis(b.detach().double()/scales[s],0)
        v,q=byte_axis(a.detach().double(),1)
        mul=nearest(p*q*(1<<22))
        need(t.isfinite(mul).all() and mul.max()<=2147483647,'multiplier overflow')
        chunks.extend(bytes(view(x)) for x in (mul.int(),u,v))
    return seal(b'I801',22,R,0,b''.join(chunks))
@dataclass
class IntegerRank:
    u:t.Tensor
    v:t.Tensor
    mul:t.Tensor
    def section(self,lo,hi):
        # 4 * 127^2 * (2^31-1) < 2^47, ties away from zero.
        a=self.u[lo:hi].long()*self.mul
        return fixed(a@self.v.long(),22)

class State:
    """Single writer. No exposed packet aliases between preflight and commit."""
    def __init__(self,m):
        self._lock=threading.Lock()
        self.q={}
        self.scale={}
        self.active=set()
        self.m=m
        for i,s in enumerate(SITES):
            source=m.layers[s][WEIGHT]
            key=f'model.layers.{s}.'+WEIGHT
            if hasattr(m,'d'):
                need(m.d[key] is source,'unexpected duplicate model view')
            w=source.half().float()
            scale=w.abs().amax(1,keepdim=True)/16384
            q=(w/scale+.5).floor().to(t.int16).contiguous()
            need(sha(q,scale)==Q16[i],'wrong base')
            self.q[s],self.scale[s]=q,scale
            m.layers[s][WEIGHT]=q.float()*scale
            if hasattr(m,'d'):m.d[key]=m.layers[s][WEIGHT]
            del source,w
        # The float compute view follows the live codes. Neither stores a clean base.
    def roots(self):
        return tuple(sha(self.q[s],self.scale[s]) for s in SITES)
    @t.no_grad()
    def change(self,remove=None,add=None):
        """The caller serializes inference and changes. Check both sites before writing."""
        with self._lock:
            need(remove is not None or add is not None,'empty transition')
            old=decode(remove) if remove is not None else {}
            new=decode(add) if add is not None else {}
            next_set=self.active.copy()
            if old:
                need(sha(remove) in next_set,'packet not installed')
                next_set.remove(sha(remove))
            if new:
                need(sha(add) not in next_set,'already installed')
                next_set.add(sha(add))
            for write in (False,True):
                for s in SITES:
                    for lo,hi in sections():
                        target=self.q[s][lo:hi]
                        z=target.int()
                        if old:z=z-old[s].section(lo,hi)
                        if new:z=z+new[s].section(lo,hi)
                        if not write:
                            if z.min() < -32768 or z.max() > 32767:raise OverflowError('transition rejected')
                        else:
                            target.copy_(z)
                            self.m.layers[s][WEIGHT][lo:hi].copy_(target.float()*self.scale[s][lo:hi])
            self.active=next_set
