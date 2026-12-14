"""Construct fixed, public block decoders. No fitting to message bytes or checkpoint."""
import json
from pathlib import Path
from itertools import product
from functools import lru_cache
import numpy as np
import alphabets as a
import check_relax

NAMES=('xor3','shear3','phase3','linear6','phase6','direct4','free6')
MODES=range(1,8)
def packed(digits):
    return sum(int(d)<<(2*i) for i,d in enumerate(digits))

def shape(mode):
    a.check(mode in MODES)
    return (3 if mode<4 else 4 if mode==6 else 6),mode in (3,5),mode>=6

def cosets(kernel):
    a.check(len(set(kernel))==16 and all(x^y in kernel for x in kernel for y in kernel))
    leaders=[min(i^k for k in kernel) for i in range(4096)]
    ids={v:i for i,v in enumerate(sorted(set(leaders)))}
    return [ids[r] for r in leaders]

def relaxed():
    best,cols,rows,hist=check_relax.read()
    a.check(best==708 and rows==[23,170,204,240])
    return [(x>>4)^((x&1)*rows[0])^(((x>>1)&1)*rows[1])^(((x>>2)&1)*rows[2])^
                  (((x>>3)&1)*rows[3]) for x in range(4096)]

@lru_cache(maxsize=7)
def tables(mode):
    """Masks for binary decoders, complete target words for phase decoders."""
    k,ternary,free=shape(mode)
    size=16 if k==3 else 256
    read=np.full(4**k,65535,'<u2')
    if mode<=3 or ternary:
        groups=a.tri(k) if ternary else a.parity(mode==2)
        for v,cell in enumerate(groups):
            for code in cell:
                j=packed(code)
                a.check(read[j]==65535)
                read[j]=v
    elif mode==4:
        data=json.loads(Path('../phase_rate/audit.json').read_bytes())
        read[:]=cosets(data['optimal']['code'])
    elif mode==6:read[:]=range(256)
    else:read[:]=relaxed()
    a.check(np.count_nonzero(read<size)==(3 if ternary else 4)**k)
    if ternary:cases=[[packed(x) for x in c] for c in groups]
    else:
        for bit in range(2*k):
            a.check(np.array_equal(read[np.arange(4**k)^(1<<bit)],read^read[1<<bit]))
        cases=[[] for i in range(size)]
        for v in product(range(4 if free else 3),repeat=k):
            mask=packed(v);group=cases[int(read[mask])]
            if group and mask.bit_count()<group[0].bit_count():group.clear()
            if not group or mask.bit_count()==group[0].bit_count():group.append(mask)
        a.check(all(cases))
        a.check(sum(c[0].bit_count() for c in cases)=={1:27,2:26,4:761,6:1024,7:708}[mode])
    starts=np.array([0]+[len(c) for c in cases]).cumsum(dtype='<u2')
    values=np.array([v for c in cases for v in c],'<u2')
    for x in (read,starts,values):x.flags.writeable=False
    return read,starts,values

def sizes():
    return {NAMES[m-1]:list(map(lambda t:t.nbytes,tables(m))) for m in MODES}

if __name__=='__main__':print(json.dumps(sizes(),indent=2))
