"""One bit for each read and write coordinate, no RNG or shared dictionary."""
from hashlib import sha256
from math import ceil, isfinite, log2
from struct import pack,unpack


def bits(x):
    a=[int(v) for v in x]
    if len(a)%8 or any(q not in (-1,1) for q in a):
        raise ValueError('sign code')
    return bytes(sum((a[j+k]>0)<<k for k in range(8)) for j in range(0,len(a),8))


def signs(data):
    return [1 if b&(1<<k) else -1 for b in data for k in range(8)]


def encode(r,g,scales):
    if len(r)!=1024 or len(g)!=2304 or len(scales)!=24 or not all(isfinite(x) for x in scales):
        raise ValueError('shape or scale')
    m=max(map(abs,scales))
    e=ceil(log2(m/32767)) if m else 0
    if not -120<=e<=80:
        raise ValueError('unsafe exponent')
    table=pack('<24h',*(round(x/2.**e) for x in scales))
    payload=pack('<4sbBH',b'V1B1',e,24,2304)+bits(r)+bits(g)+table
    return payload+sha256(payload).digest()


def decode(buf):
    if len(buf)!=504 or sha256(buf[:472]).digest()!=buf[472:]:
        raise ValueError('length or checksum')
    name,e,l,n=unpack('<4sbBH',buf[:8])
    if (name,l,n)!=(b'V1B1',24,2304) or not -120<=e<=80:
        raise ValueError('metadata')
    return signs(buf[8:136]),signs(buf[136:424]),[i*2.**e for i in unpack('<24h',buf[424:472])]
