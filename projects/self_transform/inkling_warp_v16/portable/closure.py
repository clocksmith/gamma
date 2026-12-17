"""Exact algebra check on two already fitted corrections. No inference or tuning."""
import bz2
from fractions import Fraction
from hashlib import sha256
import json
import lzma
from pathlib import Path
import struct
import sys
import zlib
from math import sqrt

ANCHORS=('5c8c0ffad2126ab50859d0e3be44638e42784cbef8c967512666d34b549f9707',
         '4e98620d7d36f17819354e5118d3d68fb1c4457ad5cc5543fda9155e26e1e58d')
SIZES=((3072,2304),(1024,2304),(1024,2304))


def read(raw,pin):
    assert len(raw)==12360 and sha256(raw).hexdigest()==pin
    assert raw[-32:]==sha256(raw[:-32]).digest()
    assert struct.unpack('<4sBBH',raw[:8])==(b'S15P',0,3,len(raw)-40)
    idx=8
    factors=[]
    for r,c in SIZES:
        q=struct.unpack_from(f'<{r+c}b',raw,idx)
        factors.append((q[:r],q[r:]))
        idx+=r+c
    scale=list(map(Fraction,struct.unpack('<72f',raw[idx:-32])))
    return [(factors[k%3],v) for k,v in enumerate(scale)]


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def bound(first,second):
    (u,v),a=first
    (s,t),b=second
    # det of each 2 by 2 Gram matrix is an exact integer.
    left=dot(u,u)*dot(s,s)-dot(u,s)**2
    right=dot(v,v)*dot(t,t)-dot(v,t)**2
    det=left*right*a*a*b*b
    energy=a*a*dot(u,u)*dot(v,v)+b*b*dot(s,s)*dot(t,t)+2*a*b*dot(u,s)*dot(v,t)
    assert det>=0 and energy>=0 and energy**2>=4*det
    # Rank over the reals follows without thresholds or a numeric SVD.
    rank=2 if det else int(energy!=0)
    residual=2*float(det)/(float(energy)+sqrt(float(energy*energy-4*det))) if det else 0.
    return rank,energy,residual


def main(root):
    blobs=[(root/f'breadth01_attention{i}.bin').read_bytes() for i in (1,2)]
    raw=b''.join(blobs)
    packs=[read(b,pin) for b,pin in zip(blobs,ANCHORS,strict=True)]
    joint=[bound(*x) for x in zip(*packs,strict=True)]
    same=[bound(a,a) for a in packs[0]]
    assert all(row[0]<=1 for row in same)
    assert all(bound(a,(a[0],-a[1]))[0]==0 for a in packs[0])
    print(json.dumps(dict(inputs=list(ANCHORS),raw=len(raw),
        codecs={name:len(codec.compress(raw)) for name,codec in [('zlib',zlib),('xz',lzma),('bzip2',bz2)]},
        exact_ranks={str(r):sum(q[0]==r for q in joint) for r in range(3)},
        same_rank_one=sum(x[0]==1 for x in same),
        minimum_fraction_lost=round(sum(x[2] for x in joint)/float(sum(x[1] for x in joint)),9)),
        sort_keys=True))


if __name__=='__main__':
    if not __debug__: raise SystemExit('Enable assertions')
    main(Path(sys.argv[1]))
