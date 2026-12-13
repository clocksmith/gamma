"""CS01. Equal per-entry displacement for three in-place integer programs."""
import hashlib, math, struct, sys, time
import numpy as np
import torch

H,W=2304,3072
TILE=64
EDGE=4096
AMP=16
SLOTS=17,23
NAMES=('translation','coupling','placebo')
MAT='self_attn.o_proj.linear.weight'
PREFIX=b'Inkling CS01 / Q16 paired columns / YES NO\0'
WIRE=struct.Struct('<4sBBBBHHHHQQ')
MASK_KEY=0x9e2ca6d475812fbb
assert WIRE.size==32 and sys.byteorder=='little'

def need(x,reason):
    if not x:raise ValueError(reason)

def raw(t):
    need(t.is_contiguous() and t.device.type=='cpu','noncanonical tensor')
    return memoryview(t.detach().numpy()).cast('B')

def digest(*bufs):
    sha=hashlib.sha256()
    for b in bufs:sha.update(b)
    return sha.hexdigest()

def units(word):
    # Every finite binary16 number is exactly an integral multiple of 2^-24.
    exponent=(word>>10)&31
    frac=word&1023
    need(exponent<31,'nonfinite readout')
    size=frac if not exponent else (1024+frac)<<(exponent-1)
    return -size if word&32768 else size

def nearest_root(numerator,denominator):
    """Nearest integer to numerator / sqrt(denominator), half away from zero."""
    square=numerator**2
    k=math.isqrt(square//denominator)
    k+=4*square>=denominator*(2*k+1)**2
    return -k if numerator<0 else k

def row_factor(head):
    need(head.shape==(2,H) and head.dtype==torch.float32,'unexpected readout')
    words=head.detach().half()
    need(torch.equal(head,words.float()) and words.is_contiguous(),'expected exact half readout')
    yes,no=words.numpy().view('<u2').tolist()
    contrast=[units(a)-units(b) for a,b in zip(yes,no,strict=True)]
    denom=sum(x*x for x in contrast)
    need(denom>0,'readout contrast absent')
    factor=AMP*math.isqrt(H)
    assert factor**2==AMP**2*H
    v=torch.tensor([nearest_root(factor*x,denom) for x in contrast],dtype=torch.int16)
    need(int(v.abs().max())<=factor,'row overflow')
    return v,bytes(raw(words))

def seal(body,base,readout):
    need(len(readout)==4*H and len(base)==2,'wrong basis')
    return hashlib.sha256(PREFIX+bytes.fromhex(''.join(base))+readout+body).digest()

def encode(mode,choice,base,readout):
    c=np.asarray(choice)
    need(c.shape==(W//2,) and c.dtype.kind in 'iu' and c.min()>=0 and c.max()<=3,'bad choices')
    bits=(c[:,None]>>np.arange(2))&1
    data=np.packbits(bits.astype('u1'),bitorder='little').tobytes()
    header=WIRE.pack(b'CS01',1,NAMES.index(mode),23,AMP,H,W,EDGE,2,MASK_KEY,len(data))
    return header+data+seal(header+data,base,readout)

def parse(blob,base,readout):
    need(type(blob) is bytes and len(blob)==448,'wrong packet type or length')
    need(blob[-32:]==seal(blob[:-32],base,readout),'base or program changed')
    magic,v,tag,layer,a,h,w,edge,span,key,n=WIRE.unpack_from(blob)
    need((magic,v,layer,a,h,w,edge,span,key,n)==(b'CS01',1,23,AMP,H,W,EDGE,2,MASK_KEY,384)
         and tag<len(NAMES),'unsupported fields')
    c=np.unpackbits(np.frombuffer(blob[32:-32],'u1'),bitorder='little')
    return NAMES[tag],torch.from_numpy(c.astype('i4')*2-1).reshape(-1,2)

def starts():
    for lo in range(0,H,TILE):yield lo,min(lo+TILE,H)

def random_pair(lo,hi):
    raw=hashlib.shake_256(b'CS01/placebo'+struct.pack('<QI',MASK_KEY,lo)).digest((hi-lo)*W)
    draws=np.frombuffer(raw,dtype='u1').reshape(hi-lo,W)
    signs=torch.from_numpy(np.where(draws<32,-1,1).astype('i1'))
    return signs[:,0::2],signs[:,1::2]

def sign(x):
    return 1-2*(x.abs()>=EDGE).to(torch.int8)

def fixed(mode,lo,hi):
    if mode=='placebo':return random_pair(lo,hi)
    if mode=='translation':
        const=torch.ones((hi-lo,W//2),dtype=torch.int8)
        return const,const
    raise ValueError(mode)

def directions(mode,q,u,lo,hi):
    """Coefficient on x and coefficients on y for a=-1 and +1 respectively."""
    if mode!='coupling':
        fx,fy=fixed(mode,lo,hi)
        return fx,fy,fy
    x,y=q[lo:hi,0::2].int(),q[lo:hi,1::2].int()
    fx=sign(y)
    dx=u[lo:hi,None].int()*fx
    return fx,sign(x-dx),sign(x+dx)

def section(src,u,ab,mode,lo,undo):
    """Compute a single paired tile. No aliased writes here."""
    oldx,oldy=src[:,0::2].int(),src[:,1::2].int()
    first=ab[:,0]*u[:,None].int()
    second=ab[:,1]*u[:,None].int()
    if mode=='coupling':
        if undo:
            y=oldy-second*sign(oldx)
            x=oldx-first*sign(y)
            crossings=(sign(x)!=sign(oldx)) & (second!=0)
        else:
            x=oldx+first*sign(oldy)
            y=oldy+second*sign(x)
            crossings=(sign(x)!=sign(oldx)) & (second!=0)
        count=int(crossings.sum())
    else:
        mx,my=fixed(mode,lo,lo+len(src))
        direction=-1 if undo else 1
        x=oldx+direction*first*mx
        y=oldy+direction*second*my
        count=0
    z=torch.stack((x,y),dim=2).flatten(1)
    return z,count

def hashes(live):
    return [digest(raw(live.m.layers[s][MAT])) for s in SLOTS]

class Writer:
    """Use one Q16 state, one live computation view, and a serial caller."""
    def __init__(self,live):
        self.live=live
        need(not live.active and live.q[23].shape==(H,W),'expected idle state')
        self.base=live.roots()
        self.views=hashes(live)
        self.current=None
    def packet(self,mode,codes):
        _,stored=row_factor(self.live.m.head)
        return encode(mode,codes,self.base,stored)
    @torch.no_grad()
    def move(self,packet,undo=False):
        start=time.monotonic()
        live=self.live
        with live._lock:
            need(not live.active and self.current==(digest(packet) if undo else None),'wrong active set')
            u,stored=row_factor(live.m.head)
            mode,ab=parse(packet,self.base,stored)
            stage=time.monotonic()
            q,scale=live.q[23],live.scale[23]
            view=live.m.layers[23][MAT]
            need(live.m.d['model.layers.23.'+MAT] is view,'wrong computation view')
            for write in (False,True):
                flips=0
                for lo,hi in starts():
                    src=q[lo:hi]
                    dst,n=section(src,u[lo:hi],ab,mode,lo,undo)
                    flips+=n
                    if not write:
                        if dst.min()<-32768 or dst.max()>32767:raise OverflowError('transaction out of bounds')
                        need(((dst-src.int()).abs()==u[lo:hi,None].int().abs()).all(),'movement mismatch')
                    else:
                        src.copy_(dst)
                        view[lo:hi].copy_(src.float()*scale[lo:hi])
                if not write:
                    expected=flips
                    mid=time.monotonic()
            self.current=None if undo else digest(packet)
            changed=time.monotonic()
            need(expected==flips,'different preflight')
            roots,views=live.roots(),hashes(live)
            need(roots[0]==self.base[0] and views[0]==self.views[0],'moved shared layer')
            if undo:
                need(roots==self.base and views==self.views,'inverse failed')
            else:
                need(roots[1]!=self.base[1] and views[1]!=self.views[1],'empty change')
            for lo,hi in starts():
                need(torch.equal(view[lo:hi],q[lo:hi].float()*scale[lo:hi]),'view mismatch')
            return dict(undo=undo,mode=mode,digest=digest(packet),codes=roots,compute=views,
                        crossed=flips,changed=int(u.count_nonzero())*W,
                        row=digest(raw(u)),decode_s=stage-start,preflight_s=mid-stage,
                        write_s=changed-mid,verify_s=time.monotonic()-changed,seconds=time.monotonic()-start)
