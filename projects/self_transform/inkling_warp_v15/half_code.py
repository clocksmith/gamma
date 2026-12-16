"""Extract one pass without referencing the unused rows at serving time."""
import math
from hashlib import sha256
import struct
from factors import decode as original
from offset_code import encode as full

SOURCES=('router01_logit1.bin','orders01_logit2float.bin','orders01_logit3float.bin')
ARMS=('early','late','earlyEqual','lateEqual')
N=12*130


def rows(source):
    return original(full(source,1.5,1.5))[0]


def energy(xs):
    return math.fsum(z*z for row in xs for z in row)


def encode(source,arm):
    i=ARMS.index(arm)
    slot=i%2
    blob=full(source,1.5,1.5)
    xs=original(blob)[0]
    portion=energy(xs[12*slot:12*slot+12])/energy(xs)
    gain=1.5/math.sqrt(portion) if i>=2 else 1.5
    data=struct.pack('<4sBBHf',b'HL15',slot,12,128,gain)+blob[8+slot*N:8+(slot+1)*N]
    result=data+sha256(data).digest()
    _,g,_=decode(result)
    if i>=2 and abs((g/1.5)**2*portion-1)>1e-6:raise ValueError('energy')
    return result


def decode(packet):
    if len(packet)!=1604 or sha256(packet[:-32]).digest()!=packet[-32:]:raise ValueError('hash')
    magic,slot,count,width,gain=struct.unpack_from('<4sBBHf',packet)
    if (magic,count,width)!=(b'HL15',12,128) or slot>1 or not 0<gain<=16:raise ValueError('header')
    xs=[[0.]*128 for _ in range(24)]
    for j,(k,*v) in enumerate(struct.iter_unpack('<h128b',packet[12:-32])):
        if not -24<=k<=0 or min(v)<-127:raise ValueError('data')
        xs[12*slot+j]=[q*2.**k for q in v]
    return xs,gain,gain


def cos(a,b):
    v=math.sqrt(energy([a])*energy([b]))
    return math.fsum(x*y for x,y in zip(a,b,strict=True))/v if v else 0.


def contrast(a,b):
    s=list(map(cos,rows(a),rows(b)))
    return math.fsum(s[:12])/12,math.fsum(s[12:])/12
