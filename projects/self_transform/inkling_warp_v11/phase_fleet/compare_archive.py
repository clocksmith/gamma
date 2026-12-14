"""Verify numerical equality independently of time and peak memory."""
from pathlib import Path
import sys,json,math


def compare(a,b):
    if isinstance(a,dict):
        assert isinstance(b,dict) and set(a)==set(b)
        for k in a:compare(a[k],b[k])
    elif isinstance(a,list):
        assert isinstance(b,list) and len(a)==len(b)
        for x,y in zip(a,b):compare(x,y)
    elif type(a)==float:assert math.isclose(a,b,rel_tol=1.e-12,abs_tol=1.e-29)
    else:assert a==b


def take(path):
    v=json.loads(path.read_bytes())
    for k in ('parent','child','python','platform','torch','numpy','rss'):v.pop(k,None)
    return {k:q for k,q in v.items() if not k.endswith('_s')}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('requires assertions')
    a,b=map(Path,sys.argv[1:])
    for name in ['conclusion.json']+['%d-%02d.json'%(i,j) for i in (1,2,3) for j in range(20)]:
        compare(take(a/name),take(b/name))
    print('All sixty transitions and initial states agree')
