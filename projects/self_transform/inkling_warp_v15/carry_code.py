"""Five-bit directions, one FP32 coefficient for each of 24 writes."""
from hashlib import sha256
import math
import struct

MODES=('echo','current','head','offset')


def sizes(mode):
    return 2304,dict(echo=2304,current=2304,head=3072,offset=0)[mode]


def encode(mode,u,v,gains):
    if (len(u),len(v))!=sizes(mode) or len(gains)!=24:raise ValueError('length')
    if not all(math.isfinite(x) and abs(x)<=4 for x in gains):raise ValueError('gain')
    b=bytearray(struct.pack('<4sBBH24f',b'WR15',MODES.index(mode),24,len(v),*gains))
    for d in [u,v]:
        for j in range(0,len(d),8):
            n=0
            for i,a in enumerate(d[j:j+8]):
                if type(a)!=int or abs(a)>15:raise ValueError('not signed')
                n|=(a+15)<<(5*i)
            b+=n.to_bytes(5,'little')
    return bytes(b)+sha256(b).digest()


def parse(mode,packet):
    x,y=sizes(mode)
    if len(packet)!=136+5*(x+y)//8 or sha256(packet[:-32]).digest()!=packet[-32:]:
        raise ValueError('length or digest')
    tag,id_,slots,r,*g=struct.unpack_from('<4sBBH24f',packet)
    if (tag,id_,slots,r)!=(b'WR15',MODES.index(mode),24,y):raise ValueError('identity')
    d=[]
    for j in range(104,len(packet)-32,5):
        word=int.from_bytes(packet[j:j+5],'little')
        d.extend(((word>>(5*i))&31)-15 for i in range(8))
    parts=d[:x],d[x:],g
    if encode(mode,*parts)!=packet:raise ValueError('representation')
    return parts
