"""Standalone bytes for a value-only program. The source file is needed only to export."""
from hashlib import sha256
from pathlib import Path
import struct

HEAD=b'V15\x01'+struct.pack('<HH',1024,2304)
TOTAL=3440
OLD='5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197'


def load(data):
    if len(data)!=TOTAL or data[:8]!=HEAD or sha256(data[:-32]).digest()!=data[-32:]:
        raise ValueError('value packet')
    gains=[int.from_bytes(data[k:k+3],'little',signed=True) for k in range(3336,3408,3)]
    if not all(gains) or len(gains)!=24 or 128 in data[8:3336]:
        raise ValueError('source range')
    return data[8:1032],data[1032:3336],gains


def export(src):
    if sha256(src).hexdigest()!=OLD:
        raise ValueError('source')
    k=8+(2304+3072)+(2304+1024)
    section=src[k:k+3328]
    table=list(struct.iter_unpack('<qBIH',src[-1472:-32]))
    gains=[q[0] for q in table[2::4]]
    prefix=HEAD+section+b''.join(q.to_bytes(3,'little',signed=True) for q in gains)
    data=prefix+sha256(prefix).digest()
    a,b,g=load(data)
    if (a+b,g)!=(section,gains):
        raise ValueError('roundtrip')
    return data


if __name__=='__main__':
    import sys
    old=Path(__file__).resolve().parents[1]/'inkling_warp_v14/task_packets/rank1.bin'
    data=export(old.read_bytes())
    with Path(sys.argv[1]).open('xb') as f:
        f.write(data)
    print(len(data),sha256(data).hexdigest())
