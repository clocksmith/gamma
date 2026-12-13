"""QR01 on adjacent output rows of one query matrix. Little-endian CPU reference."""
import hashlib,struct,sys,threading,time
import numpy as np
import torch as t

SITE='self_attn.q_proj.linear.weight'
OUTPUT,WIDTH=3072,2304
PAIRS=OUTPUT//2
TILE=32
LABEL=b'Inkling2Mini/QR01/Q16-pair\0'
WIRE=struct.Struct('<4sBBBBHHHHIIQ')
HEADER=WIRE.pack(b'QR01',1,23,24,2,OUTPUT,WIDTH,16,257,32,16384,384)
assert WIRE.size==32 and sys.byteorder=='little'

def require(test,why):
    if not test:raise ValueError(why)

def buf(x):
    require(x.is_contiguous() and x.device.type=='cpu','invalid tensor storage')
    return memoryview(x.detach().numpy()).cast('B')

def sha(*pieces):
    h=hashlib.sha256()
    for piece in pieces:h.update(piece)
    return h.hexdigest()

def seal(base,body):
    return hashlib.sha256(LABEL+bytes.fromhex(base)+body).digest()

def packet(base,actions):
    v=np.asarray(actions)
    require(v.shape==(PAIRS,) and v.dtype.kind in 'iu' and v.min()>=0 and v.max()<=2,'instruction')
    codes=(v.astype('u1').reshape(-1,4)*np.array([1,4,16,64],dtype='u1')).sum(1,dtype='u1')
    body=HEADER+codes.tobytes()
    return body+seal(base,body)

def parse(base,blob):
    require(type(blob)==bytes and len(blob)==448 and blob[:32]==HEADER,'identity')
    require(blob[416:]==seal(base,blob[:416]),'checksum')
    src=np.frombuffer(blob[32:416],'u1')
    words=((src[:,None]>>np.arange(0,8,2))&3).reshape(-1)
    require((words!=3).all(),'reserved instruction')
    return t.tensor([0,-1,1],dtype=t.int32)[t.from_numpy(words)]

def round_near(x,d):
    return (x+(d//2)-((x<0).int() if d%2==0 else 0))//d

def step(src,signs):
    """Return widened results, signed min/max over every intermediate, not saturation."""
    x=src[:,0,:].int()
    y=src[:,1,:].int()
    s=signs.reshape(-1,1).int()
    a=x-s*round_near(y,16)
    b=y+s*round_near(32*a,257)
    c=a-s*round_near(b,16)
    return (t.stack((c,b),dim=1),min(int(z.min()) for z in (a,b,c)),max(int(z.max()) for z in (a,b,c)))

def quantize(fp):
    require(fp.shape==(OUTPUT,WIDTH) and fp.dtype==t.float32 and fp.is_contiguous(),'shape')
    half=fp.half()
    projected=half.float().reshape(PAIRS,2,WIDTH)
    scale=projected.abs().amax((1,2),keepdim=True)/16384
    require((scale>0).all() and t.isfinite(scale).all(),'pair scale')
    code=(projected/scale+.5).floor().short().contiguous()
    require(t.equal(code.abs().amax((1,2)),t.full((PAIRS,),16384,dtype=t.int16)),'peak')
    return code,scale,sha(buf(half))

def tiles():
    for i in range(0,PAIRS,TILE):yield i,i+TILE

class Query:
    """Install or invert one packet. The experiment has no concurrent inference."""
    def __init__(self,m):
        self.m=m
        self.view=m.layers[23][SITE]
        require(m.d['model.layers.23.'+SITE] is self.view,'view alias')
        self.original=sha(buf(self.view))
        self.q,self.scale,self.half=quantize(self.view)
        self.lock=threading.Lock()
        self.current=None
        for i,j in tiles():
            self.view[2*i:2*j].copy_((self.q[i:j].float()*self.scale[i:j]).flatten(0,1))
        self.base,self.compute=self.hashes()

    def hashes(self):
        return sha(buf(self.q),buf(self.scale)),sha(buf(self.view))

    @t.no_grad()
    def move(self,blob,undo=False):
        tick=time.monotonic()
        with self.lock:
            require(self.m.layers[23][SITE] is self.view and self.m.d['model.layers.23.'+SITE] is self.view,'replaced view')
            identity=sha(blob)
            require(self.current==(identity if undo else None),'wrong active program')
            signs=parse(self.base,blob)*(-1 if undo else 1)
            decoded=time.monotonic()
            expected=self.last if undo else (self.base,self.compute)
            require(self.hashes()==expected,'current bytes changed')
            for write in (False,True):
                low=0;high=0;changed=0;movement=0.
                for i,j in tiles():
                    src=self.q[i:j]
                    value,mi,ma=step(src,signs[i:j])
                    low,high=min(mi,low),max(ma,high)
                    if not write:
                        if low< -32768 or high>32767:raise OverflowError('intermediate out of range')
                        changed+=int((value!=src).sum())
                        movement+=float(((value-src.int()).double()*self.scale[i:j]).square().sum())
                    else:
                        src.copy_(value)
                        self.view[2*i:2*j].copy_((src.float()*self.scale[i:j]).flatten(0,1))
                if not write:
                    expected_stats=(low,high,changed,movement)
                    checked=time.monotonic()
            self.current=None if undo else identity
            written=time.monotonic()
            self.last=self.hashes()
            require(expected_stats[:2]==(low,high),'changed inputs during commit')
            if undo:require(self.last==(self.base,self.compute),'inverse')
            require((self.last[0]==expected[0])==(expected_stats[2]==0),'unexpected change')
            for i,j in tiles():
                require(t.equal(self.view[2*i:2*j],(self.q[i:j].float()*self.scale[i:j]).flatten(0,1)),'view')
            end=time.monotonic()
            return dict(inverse=undo,sha=identity,roots=self.last,active=int(signs.count_nonzero()),
                        lo=low,hi=high,changed=expected_stats[2],movement=expected_stats[3]**.5,
                        decode_s=decoded-tick,preflight_s=checked-decoded,write_s=written-checked,
                        verification_s=end-written,seconds=end-tick)
