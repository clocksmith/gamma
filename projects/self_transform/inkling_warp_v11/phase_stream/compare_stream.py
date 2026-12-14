"""Check two measurements, admitting differences in clocks and working memory."""
from pathlib import Path
import json,sys,math


def same(x,y):
    if type(x)!=type(y):raise ValueError('type')
    if isinstance(x,dict):
        if set(x)!=set(y):raise ValueError('fields')
        for k in x:
            if k.endswith('_s') or k in ('rss','parent','child','platform','python','numpy','torch'):continue
            same(x[k],y[k])
    elif isinstance(x,list):
        for p,q in zip(x,y,strict=True):same(p,q)
    elif isinstance(x,float):
        if not math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-15):raise ValueError('numerical difference')
    elif x!=y:raise ValueError('disagreement')


if __name__=='__main__':
    a,b=map(Path,sys.argv[1:])
    for f in [f'{i:02d}.json' for i in range(16)]+['conclusion.json']:
        same(json.loads((a/f).read_bytes()),json.loads((b/f).read_bytes()))
    print('All 16 steps, installed hashes and program recoveries agree.')
