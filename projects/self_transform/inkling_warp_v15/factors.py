"""Separate the two effects of an intervention applied before the sigmoid."""
from hashlib import sha256
import math
import struct

SCALE=(0,1,1.5)
MODEL='7ddd3f261a4722ac539832df32e38e63f4b0580650cd78a3d195bc4b874d1714'
GRID=((1,1),(1,0),(0,1),(1,1.5),(1.5,1),(1.5,1.5),(1.5,0),(0,1.5))
ARMS=('both','order','blend','byte','calibrated')


def row(start):
    if sha256(start).hexdigest()!=MODEL:
        raise ValueError('wrong origin')
    return list(struct.iter_unpack('<128f',start[8:-32]))


def encode(start,alpha,beta):
    h=struct.pack('<4sBBH',b'ODD1',SCALE.index(alpha),SCALE.index(beta),3072)
    data=bytearray(h)
    for d in row(start):
        scale=math.ceil(math.log2(max(map(abs,d))/127))
        q=[round(v*2**-scale) for v in d]
        if not (-24<=scale<=0 and max(map(abs,q))<=127):
            raise ValueError('quantizer')
        data+=struct.pack('<h128b',scale,*q)
    return bytes(data)+sha256(data).digest()


def decode(data):
    if len(data)!=3160 or sha256(data[:-32]).digest()!=data[-32:]:
        raise ValueError('record')
    prefix,i,j,n=struct.unpack_from('<4sBBH',data)
    if prefix!=b'ODD1' or n!=3072 or max(i,j)>=len(SCALE) or (SCALE[i],SCALE[j]) not in GRID:
        raise ValueError('version')
    slopes=[]
    for scale,*q in struct.iter_unpack('<h128b',data[8:-32]):
        if scale< -24 or scale>0 or min(q)<-127:
            raise ValueError('coefficients')
        slopes.append([v*2.**scale for v in q])
    return slopes,SCALE[i],SCALE[j]
