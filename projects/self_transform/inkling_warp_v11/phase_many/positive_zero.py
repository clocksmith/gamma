"""Independent check of every new inactive projection using only the pinned source.
Reconvert BF16 through FP32. Compare IEEE addition of positive zero to the separate
integer rule that changes precisely the sign bit of negative zero.
"""
from pathlib import Path
import json,hashlib,sys
import numpy as np
from provider import keys,label,provisioned


def need(p):
    if not p:raise ValueError('source mismatch')


def sha(x):return hashlib.sha256(x).hexdigest()


def inspect(pipe):
    new=json.loads(Path('../phase_fourth/fourth.json').read_bytes())['projections']
    source=None if pipe else provisioned(True)
    results=[]
    for record,k in zip(new,keys(True),strict=True):
        n=384*2304
        data=sys.stdin.buffer.read(2*n) if pipe else next(source)
        need(len(data)==2*n and record['key']==label(k) and sha(data)==record['raw'])
        num=(np.frombuffer(data,'<u2').astype('<u4')*65536).view('<f4')
        a=num.astype('<f2')
        need(np.isfinite(a).all() and sha(a)==record['initial'])
        old=a.view('<u2')
        added=(a.astype('f8')+np.float64(0.)).astype('<f2').view('<u2')
        alt=old.copy()
        positions=np.flatnonzero(alt==32768)
        alt[positions]=0
        need(np.array_equal(added,alt) and len(positions)==int(np.count_nonzero(added!=old)))
        results.append(dict(key=record['key'],base=sha(a),ordinary=sha(added),
            count=len(positions),position_sha=sha(positions.astype('<u4'))))
    need(len(results)==24 and (not pipe or not sys.stdin.buffer.read(1)))
    return results


if __name__=='__main__':
    need(sys.argv[1:] in ([],['--pipe']))
    print(json.dumps(inspect(bool(sys.argv[1:])),sort_keys=True,indent=2))
