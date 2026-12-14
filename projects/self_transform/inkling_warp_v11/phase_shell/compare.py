"""Cross-platform comparison of a new enumeration with the archived calibration."""
import json
import math
import sys
from pathlib import Path


def compare(x,y):
    if type(x)!=type(y):
        raise ValueError('type')
    if type(x)==dict:
        assert set(x)==set(y)
        for k in x:
            if k not in ('seconds','elapsed_s','rss','numpy','python'):
                compare(x[k],y[k])
    elif type(x)==list:
        for a,b in zip(x,y,strict=True):
            compare(a,b)
    elif type(x)==float:
        assert math.isclose(x,y,rel_tol=1e-12)
    else:
        assert x==y


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('verification requires assertions')
    compare(json.loads(Path('measured.json').read_bytes()),json.load(sys.stdin))
    print('All cells and reconstituted state bits match.')
