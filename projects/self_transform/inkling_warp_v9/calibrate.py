"""Exploratory. The label-free operating point uses balance on fitting pairs."""
import json,math,statistics
from pathlib import Path
def load(name):return json.loads(Path(name+'.json').read_text())
rows=load('dev')
gold={v['id']:v['gold']=='YES' for v in rows}
tests={v['id'] for v in rows if v['part']=='dev'}
extra=load('extra')
margins={arm:{} for arm in [*extra,'retrieve']}
for r in load('primary')+load('retrieved'):
    margins[r['arm']][r['id']]=r['margin']
for arm,params in extra.items():
    if 'scores' in params:margins[arm]=params['scores']
def intercept(fit):
    assert len(fit)==8 and not (fit.keys() & tests)
    assert sum(gold[k] for k in fit)==4
    lo,hi=-100.,100.
    for _ in range(70):
        mid=(lo+hi)/2
        if sum(1/(1+math.exp(-x-mid)) for x in fit.values())<4:lo=mid
        else:hi=mid
    return (lo+hi)/2
def score(c,bias=0):
    assert c.keys()==tests
    correct={k for k,x in c.items() if (x+bias>0)==gold[k]}
    order=[]
    both=0
    for i in range(4,16):
        l,r=[f'dev-{i}-{j}' for j in (0,1)]
        assert gold[l]!=gold[r]
        if (c[l]-c[r])*(1 if gold[l] else -1)>0:order.append(i)
        both+=int(l in correct and r in correct)
    return dict(correct=len(correct),both=both,ordered=order,
                changed_from_base=sorted(k for k in tests if (c[k]+bias>0)!=(margins['q'][k]>0)))
results={}
for arm,c in margins.items():
    d=dict(raw=score(c))
    if arm!='retrieve':
        winner=min(extra[arm]['variants'],key=lambda x:x['risk'])
        assert extra[arm]['sign']==winner['sign']
        bias=intercept(winner['fit'])
        d.update(bias=bias,calibrated=score(c,bias))
    results[arm]=d
print(json.dumps(results,indent=2))
