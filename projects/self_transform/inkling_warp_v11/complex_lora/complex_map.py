"""Finite pair lifts. Synthesis depends on the packet, shared row scales and the current pair only."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib, math, struct, time
import torch as t

ARMS={'half2':(2,16),'byte4':(4,8),'four8':(8,4),'two16':(16,2),
      'fit4':(4,8),'linear':(8,4),'fit16':(16,2),
      'field':(8,4),'cayley':(8,4),'harmonic':(8,4),'radial':(8,4)}
COMPLEX=('cayley','harmonic','radial')
CONTROL=tuple(k for k in ARMS if k not in COMPLEX)
LEARNED=tuple(ARMS)[4:]
HEAD=struct.Struct('<4sBBBBHHH2x32s')
SCHEMA=b'Inkling signed Q16 o_proj, adjacent pairs, CPU fp64 round half away v1\x00'
TILE=64

def check(ok,message):
    if not ok: raise ValueError(message)
def view(x):
    return memoryview(x.detach().contiguous().numpy()).cast('B')
def sha(*items):
    h=hashlib.sha256()
    for item in items:h.update(view(item) if isinstance(item,t.Tensor) else item)
    return h.hexdigest()

def round_at(x,train=False):
    r=x.sign()*(x.abs()+.5).floor()
    return x+(r-x).detach() if train else r

def integers(x,bits,train=False):
    if bits==2:
        return round_at((x+3).clamp(0,6)*.5,train)*2-3
    bound=2**(bits-1)-1
    return round_at(x.clamp(-bound,bound),train)

def pack_codes(x,bits):
    if bits==16:
        return bytes(view(x.half()))
    q=integers(x,bits)
    i=((q+3)/2 if bits==2 else q+2**(bits-1)).byte().reshape(-1,8//bits)
    b=i[:,0].clone()
    for j in range(1,i.size(1)):b.bitwise_or_(i[:,j]<<(bits*j))
    return bytes(view(b))

def unpack_codes(buf,bits,shape):
    if bits==16:
        return t.frombuffer(buf,dtype=t.float16).view(*shape).double()
    b=t.frombuffer(buf,dtype=t.uint8)
    v=t.stack([(b>>(bits*i))&(2**bits-1) for i in range(8//bits)],1).reshape(shape).double()
    if bits==2:return v*2-3
    check(int(v.min())>0,'reserved coefficient')
    return v-2**(bits-1)

@dataclass
class Coeff:
    u: t.Tensor
    v: t.Tensor
    scales: t.Tensor
    fn: t.Tensor
    level: t.Tensor

def encode(arm,site,root,c):
    r,b=ARMS[arm]
    h,w=c.u.shape[0],c.v.shape[1]
    check(c.u.shape==(h,r) and c.v.shape==(r,w) and c.scales.shape==(2,r)
          and c.fn.shape==(8,) and c.level.shape==(2,) and site in (17,23),'dimensions')
    header=HEAD.pack(b'CX01',list(ARMS).index(arm),site,r,b,h,w,8,bytes.fromhex(root))
    params=t.cat((c.level,c.fn,c.scales.flatten())).float()
    check(bool(t.isfinite(params).all()) and min(c.level)>0 and c.scales.min()>0,'invalid scales')
    body=(header+bytes(view(params))).ljust(224,b'\x00')+pack_codes(c.u,b)+pack_codes(c.v,b)
    check(len(body)==224+(h+w)*4,'storage')
    return body+bytes.fromhex(sha(SCHEMA,body))

def decode(packet,site,root,shape):
    check(type(packet) is bytes and len(packet)==256+sum(shape)*4,'length')
    check(sha(SCHEMA,packet[:-32])==packet[-32:].hex(),'integrity')
    magic,i,j,r,b,h,w,n,digest=HEAD.unpack_from(packet)
    check(magic==b'CX01' and i<len(ARMS) and j==site and site in (17,23) and n==8 and (h,w)==shape
          and digest.hex()==root,'site')
    arm=tuple(ARMS)[i]
    check(ARMS[arm]==(r,b),'wrong operator')
    buf=memoryview(bytearray(packet))
    end=HEAD.size+(10+2*r)*4
    check(not any(buf[end:224]),'noncanonical padding')
    f=t.frombuffer(buf[HEAD.size:end],dtype=t.float32).double()
    level,fn,sc=f[:2],f[2:10],f[10:].view(2,r)
    cut=224+h*4
    u=unpack_codes(buf[224:cut],b,(h,r))
    v=unpack_codes(buf[cut:-32],b,(r,w))
    check(all(bool(t.isfinite(x).all()) for x in [f,u,v]) and level.min()>0 and sc.min()>0
          and fn.abs().max()<=5,'bad coefficient')
    return arm,Coeff(u*sc[0],v*sc[1,:,None],sc,fn,level)

def factors(arm,a,b):
    """Map a low-rank field into translation, half-angle tangent and two shear amplitudes."""
    d,w=a.level
    z=b/d
    re,im=z[:,::2],z[:,1::2]
    f=a.fn
    if arm in ('field','radial'):
        radius=(re.square()+im.square())
        g=radius/(1+radius)
        gain=1+.5*f[6].tanh()*g
        phase=.5*f[7].tanh()*g
        c,s=gain*phase.cos(),gain*phase.sin()
        re,im=c*re-s*im,s*re+c*im
    if arm in COMPLEX:
        half=(.25*d/w*(f[0]+f[1]*re+f[2]*im).tanh()).clamp(-.125,.125)
        beta=2*half/(1+half.square())
    else:
        half=beta=None
    return d*re,d*im,half,beta

def lift(words,scale,field,arm,a,undo=False,training=False):
    """All arithmetic is on CPU. Reject at any intermediate, including the inverse."""
    dx,dy,h,b=factors(arm,a,field)
    rnd=lambda v:round_at(v,training)
    x,y=words[:,::2].double(),words[:,1::2].double()
    dx,dy=rnd(dx/scale),rnd(dy/scale)
    d,w=a.level
    sine=arm in ('harmonic','radial')
    if sine:
        freq=t.exp(a.fn[5].clamp(-2,2))/w
        gx,gy=(.5*d/scale)*a.fn[3].tanh(),(.5*d/scale)*a.fn[4].tanh()
    def safe(q):
        if not training:
            check(float(q.amin())>=-32768 and float(q.amax())<=32767,'pair overflow')
        return q
    if undo:
        x,y=safe(x-dx),safe(y-dy)
        if sine:
            y=safe(y-rnd(gy*t.sin(freq*scale*x)))
            x=safe(x-rnd(gx*t.sin(freq*scale*y)))
        if h is not None:
            x=safe(x+rnd(h*y))
            y=safe(y-rnd(b*x))
            x=safe(x+rnd(h*y))
    else:
        if h is not None:
            x=safe(x-rnd(h*y))
            y=safe(y+rnd(b*x))
            x=safe(x-rnd(h*y))
        if sine:
            x=safe(x+rnd(gx*t.sin(freq*scale*y)))
            y=safe(y+rnd(gy*t.sin(freq*scale*x)))
        x,y=safe(x+dx),safe(y+dy)
    return t.stack((x,y),2).flatten(1)

def walk(q,s,a,arm,undo=False,write=False,target=None):
    stats=dict(sse=0.,moved_ss=0.,changed=0,peak=0)
    for start in range(0,q.size(0),TILE):
        sl=slice(start,start+TILE)
        field=a.u[sl]@a.v
        out=lift(q[sl],s[sl],field,arm,a,undo=undo)
        if target is not None:
            dw=(out-q[sl])*s[sl]
            stats['sse']+=float((dw-target[sl]).square().sum())
            stats['moved_ss']+=float(dw.square().sum())
            stats['changed']+=int(dw.count_nonzero())
            stats['peak']=max(stats['peak'],int(out.abs().max()))
        if write:q[sl].copy_(out)
    return stats

def transition(q,s,packet,site,root,prior,undo=False,target=None):
    start=time.perf_counter()
    check(q.dtype==t.int16 and s.dtype==t.float32 and s.shape==(q.shape[0],1) and
          q.is_contiguous() and s.is_contiguous() and s.min()>0 and
          t.isfinite(s).all() and sha(q,s)==prior,'unexpected lattice')
    check(undo or prior==root,'starting state')
    arm,a=decode(packet,site,root,tuple(q.shape))
    mark=time.perf_counter()
    walk(q,s,a,arm,undo)
    mid=time.perf_counter()
    stats=walk(q,s,a,arm,undo,True,target)
    stop=time.perf_counter()
    after=sha(q,s)
    if undo:check(after==root,'bitwise inverse failed')
    end=time.perf_counter()
    return dict(**stats,sha=after,read_s=mark-start,preflight_s=mid-mark,write_and_measure_s=stop-mid,
                check_s=end-stop,total_s=end-start)

def apply_pair(q,s,packet,site,root,target):
    fwd=transition(q,s,packet,site,root,root,target=target)
    inv=transition(q,s,packet,site,root,fwd['sha'],True)
    return dict(relative=math.sqrt(fwd['sse']/float(target.square().sum())),
                apply=fwd,undo=inv,packet_sha=sha(packet),packet_bytes=len(packet))
