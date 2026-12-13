"""Exact counts, decisions, identifiers and keys. At most 1e-12 on floating diagnostics."""
from pathlib import Path
import math,sys
from score_duel import decode

def same(x,y,p=()):
    if type(x)==float==type(y):
        if x==y:return 0.
        if not math.isfinite(x+y) or abs(x-y)>1.e-12:raise ValueError(p)
        return abs(x-y)
    if type(x)!=type(y):raise ValueError(p)
    if type(x)==dict:
        assert x.keys()==y.keys(),p
        return max((same(x[k],y[k],p+(k,)) for k in x),default=0.)
    if type(x)==list:
        return max((same(a,b,p+(i,)) for i,(a,b) in enumerate(zip(x,y,strict=True))),default=0.)
    if x!=y:raise ValueError(p)
    return 0.
if __name__=='__main__':
    print('Largest absolute difference',same(decode(Path(sys.argv[1]).read_text()),decode(sys.stdin.read())))
