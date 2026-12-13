import math, base64
from tail import *
dev=json.load(open('dev.json'))
batch=tapes('dev.log')
assert len(batch)==32
a,b,_,digest=read_adapter('dense.bin')
p=json.load(open('programs.json'))
assert digest==p['adapter']==json.load(open('two.json'))['adapter']
raw=base64.b64decode(p['out'][0]['packet'])
pairs=[int.from_bytes(raw[i:i+2],'little') for i in range(48,488,10)]
assert len(set(pairs))==44
cols=[2*i+j for i in pairs for j in (0,1)]
restricted=t.zeros_like(a)
restricted[cols]=a[cols]
dirs={'restricted':restricted*a.norm()/restricted.norm(),'omitted':a-restricted}
fit=[r for r in dev if r['part']=='fit']
offset=t.stack([batch[r['id']][0][-1]@a for r in fit if r['gold']=='YES']).mean()*b
choices=json.load(open('choices.json'))['signs']
result={}
for arm in ['q',*choices,'two',*dirs]:
    variants=[]
    for sign in ([1,-1] if arm in ['two',*dirs] else [choices.get(arm,1)]):
        mat=W
        if arm not in ['q','lora','steer',*dirs]:
            mat=t.from_file(arm+str(sign)+'.weight',size=W.numel()).view_as(W)
        def score(r):
            x=batch[r['id']]
            k=x[0]
            proj=k@mat.T
            if arm=='steer': proj+=sign*offset
            if arm in ['lora',*dirs]:proj+=sign*(k@dirs.get(arm,a))[:,None]*b
            return forward(x,proj)[0]
        margins={r['id']:score(r) for r in fit}
        risk=sum(math.log1p(math.exp(margins[r['id']]*(1 if r['gold']=='NO' else -1))) for r in fit)/len(fit)
        variants.append(dict(fit=margins,risk=risk,sign=sign))
    winner=min(variants,key=lambda x:x['risk'])
    entry=dict(variants=variants,sign=winner['sign'])
    if arm not in choices and arm!='q':
        sign=winner['sign']
        if arm=='two':
            mat=t.from_file('two'+str(sign)+'.weight',size=W.numel()).view_as(W)
        entry['scores']={r['id']:score(r) for r in dev if r['part']=='dev'}
    result[arm]=entry
print(json.dumps(result,indent=2,allow_nan=False))
