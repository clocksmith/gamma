"""Evaluate on CPU. No parameter fitting outside the eight supports."""
from tail import *
import math
rows=json.load(open('dev.json'))
fit=[v for v in rows if v['part']=='fit']
screen=tapes('dev.log')
dev=[v for v in rows if v['part']=='dev']
mode=sys.argv[1]
assert len(fit)==8
if mode=='fit':
    tests=fit
    data=screen
elif mode=='dev':
    tests=dev
    data=screen
elif mode=='retrieve':
    tests=dev
    data=tapes('demos.log')
elif mode=='parity':
    tests=[dict(id='missing-5-1'),dict(id='retrieve')]
    data=tapes('parity.log','fastcache')
elif mode=='confirm':
    tests=json.load(open('blind.json'))
    data=tapes('blind.log')
    assert len(tests)==len(data)==64 and not any('gold' in v for v in tests)
    retrieved=tapes('blind_demos.log')
else: raise ValueError(mode)
assert all(r['id'] in data for r in tests)
curves=('translation','rotation','sine','sineOnly')
arms=(*curves,'lora','steer')
params=json.load(open('programs.json'))
a,b,meta,digest=read_adapter('dense.bin')
assert digest==params['adapter']
pos=t.stack([screen[v['id']][0][-1] for v in fit if v['gold']=='YES'])
offset=(pos@a).mean()*b
def margin(x,arm,sign):
    k=x[0]
    if arm in curves:
        weight=t.from_file(arm+str(sign)+'.weight',size=W.numel()).view_as(W)
        p=k@weight.T
    else:
        p=k@W.T
        if arm=='lora': p+=sign*(k@a)[:,None]*b
        elif arm=='steer': p+=sign*offset
        else: assert arm in ('q','retrieve')
    return forward(x,p)

if mode=='fit':
    losses={}
    def risk(arm,sign):
        vals=[margin(screen[r['id']],arm,sign)[0] for r in fit]
        return sum(math.log1p(math.exp(v if r['gold']=='NO' else -v)) for v,r in zip(vals,fit))/len(fit)
    for arm in arms:
        losses[arm]=[risk(arm,sign) for sign in [1,-1]]
    result=dict(losses=losses,signs={k:1 if x<=y else -1 for k,(x,y) in losses.items()})
else:
    signs=json.load(open('choices.json'))['signs']
    compare=['retrieve'] if mode=='retrieve' else ['q'] if mode=='parity' else ['q',*arms]
    if mode=='confirm': compare.append('retrieve')
    result=[]
    for r in tests:
        key=r['id']
        features={}
        for arm in compare:
            x=(retrieved if arm=='retrieve' and mode=='confirm' else data)[key]
            value,states=margin(x,arm,signs.get(arm,1))
            features[arm]=states['feature']
            result.append(dict(id=key,arm=arm,margin=value))
        if mode=='dev':
            for other in ('translation','rotation'):
                v=features[other]
                print(key,other,float((features['sine']-v).norm()/v.norm()),file=sys.stderr)
print(json.dumps(result,indent=2,allow_nan=False))
