"""Turn two frozen open fits into content-addressed pass schedules. No optimizer."""
import json
import math
from pathlib import Path
from hashlib import sha256
import struct
import sys

HERE=Path(__file__).resolve().parent
MODEL='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
KERNEL='1b0820e411e81999179ba7841d903ca92899532f6f58dfb98cba98fe6e24a0c8'
A='5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197'
B='e46ff98f980c87dad82cb9bfe396c6cb2ee842e303d9bbdce9cd4894bc84fa81'
VISITS=list(range(6))+list(range(6,18))*3+list(range(18,24))
DESIGNS={
    'plain':[], 'shots':[], 'retrieve':[], 'repeat':['repeat'], 'write':['write'], 'find':['find'], 'middle':['middle'],
    'passes':['write','middle'], 'both':['write','find'],
    'layers':['front','back'], 'static':['repeat','find']
}


def checked(file,h):
    data=file.read_bytes()
    assert sha256(data).hexdigest()==h,file
    return data


def encode(which):
    writer=which in ('write','front','repeat')
    origin=A if writer else B
    b=checked(HERE/('../../inkling_warp_v14/task_packets/rank1.bin' if writer
                    else '../receipts/greptrain02.bin'),origin)
    assert b[:4] in (b'ST14',b'S15P') and sha256(b[:-32]).digest()==b[-32:]
    def gain(layer,f):
        if writer:
            return struct.unpack_from('<q',b,8+14464+15*(4*layer+f))[0]/2**38
        return struct.unpack_from('<f',b,8+12032+4*(3*layer+f))[0]
    def scale(t,l):
        if which=='write' and 6<=l<18:
            return 0 if 18<=t<30 else math.sqrt(1.5)
        if which=='middle':return int(18<=t<30)
        if which=='front':return int(l<12)
        if which=='back':return int(l>=12)
        return 1
    gains=[gain(l,f)*scale(t,l) for t,l in enumerate(VISITS) for f in range(3)]
    assert all(map(math.isfinite,gains)) and len(gains)==144
    data=b'S16P'+bytes.fromhex(MODEL+KERNEL+origin)+b[8:8+12032]+struct.pack('<144f',*gains)
    return data+sha256(data).digest()


def build(out):
    checked(HERE/'../gpu/rank1.wgsl',KERNEL)
    meta={}
    for name in sorted(set(sum(DESIGNS.values(),[]))):
        data=encode(name)
        assert len(data)==12740
        meta[name]=sha256(data).hexdigest()
        with (out/(name+'.bin')).open('xb') as f:f.write(data)
    assert len(set(meta.values()))==len(meta)
    with (out/'registry.json').open('x') as f:
        f.write(json.dumps(dict(model=MODEL,kernel=KERNEL,skills=meta,sets=DESIGNS),indent=2)+'\n')
    return meta


if __name__=='__main__':
    if not __debug__: raise SystemExit('Checks required')
    print(build(Path(sys.argv[1])))
