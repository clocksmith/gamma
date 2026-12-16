"""Encode any selected pre-sigmoid fit in exactly the ODD1 representation."""
import math
import struct
from hashlib import sha256
from factors import SCALE,GRID,decode


def encode(source,a,b):
    if (len(source)!=12328 or source[:8]!=struct.pack('<4sBBH',b'S15P',6,3,12288)
            or sha256(source[:-32]).digest()!=source[-32:] or (a,b) not in GRID):
        raise ValueError('logit fit')
    result=bytearray(struct.pack('<4sBBH',b'ODD1',SCALE.index(a),SCALE.index(b),3072))
    for v in struct.iter_unpack('<128f',source[8:-32]):
        if not all(map(math.isfinite,v)):raise ValueError('nonfinite row')
        k=math.ceil(math.log2(max(map(abs,v))/127))
        if not -24<=k<=0:raise ValueError('range')
        words=[round(z*2**-k) for z in v]
        if max(map(abs,words))>127:raise ValueError('rounding')
        result+=struct.pack('<h128b',k,*words)
    output=bytes(result)+sha256(result).digest()
    if decode(output)[1:]!=(a,b):raise ValueError('order')
    return output
