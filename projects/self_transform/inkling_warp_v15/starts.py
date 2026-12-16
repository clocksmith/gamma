"""Reproduce the six initialized vectors and the neutral program for each fit."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
import torch as t


def start(seed):
    rng=t.Generator().manual_seed(seed)
    vectors=[]
    for width in (3072,1024,1024):
        for n in (width,2304):
            z=(32*t.randn(n,generator=rng)).round().clamp(-127,127).to(t.int8)
            vectors.append(z.numpy().tobytes())
    head=struct.pack('<4sBBH',b'S15P',0,3,12320)
    body=head+b''.join(vectors)+bytes(72*4)
    return body+sha256(body).digest()


if __name__=='__main__':
    log=Path(sys.argv[1])
    root=Path(sys.argv[2])
    for k in range(1,4):
        name='attention'+str(k)
        r,=[q for q in map(json.loads,log.read_text().splitlines()) if
            q['event']=='initialize' and q['arm']==name]
        row=start(151900+k)
        assert sha256(row).hexdigest()==r['initial'] and len(row)==12360
        with (root/('start'+str(k)+'.bin')).open('xb') as out:
            out.write(row)
