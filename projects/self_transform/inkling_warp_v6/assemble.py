"""Join recorded decisions, check byte and functional invariants without reading gold."""
from fit import *
def records(name):
    z=[json.loads(l) for l in open(name+'.jsonl')]
    assert z[-1]['type']=='done'
    root=next(r['root'] for r in z if 'root' in r)
    start=[r for r in z if r['type']=='open']
    assert all(r['source']==hashlib.sha256(open('run.mjs','rb').read()).hexdigest() for r in start)
    for item in [r for r in z if r['type']=='data']:
        for k in ['examples','support']+(['plans'] if name=='check' else []):
            assert item[k]==hashlib.sha256(open(k+'.json','rb').read()).hexdigest()
    return root,[r for r in z if r['type']==name and 'root' not in r]
root,base=records('base')
r,prompt=records('prompt')
s,check=records('check')
assert r==s==root and (len(base),len(prompt),len(check))==(96,48,24)
plans=json.load(open('plans.json'))
trace=json.load(open('trace.json'))
w=np.load('adapters.npz')
gpu={}
for g in check:
    b,a=str(g['block']),g['arm']
    assert g['revert']['sha']==root
    assert (g['install']['sha']==root)==(trace[b][a]['count']==0)
    for row in g['results']:
        gpu[b,a,row['id']]=row['answer']
def decision(m): return 'YES' if m>0 else 'NO'
out=[]
diag=[]
for i,c in enumerate(cases):
    if c['pair']<3: continue
    k,b=c['id'],str(c['block'])
    answers={'base':base[i]['answer'],'prompt':next(p['answer'] for p in prompt if p['id']==k)}
    d={'id':k,'externalBase':decision(X[i].sum())}
    for a in ['fixed','evolving']:
        answers[a]=gpu[b,a,k]
        bits=np.unpackbits(np.frombuffer(base64.b64decode(plans[b][a])[28:316],dtype='u1'),bitorder='little').astype(float)
        assert bits.sum()==trace[b][a]['count']
        d[a]=decision(X[i]@(1-2*bits))
        answers['text'+a.capitalize()]=decision(X[i].sum()+trace[b][a]['shift'])
    for a in ['adapter','online']:
        answers[a]=decision(X[i].sum()+H[i]@w[a+b])
    diag.append(d)
    out.extend(dict(id=k,arm=a,answer=v) for a,v in answers.items())
with open('answers.jsonl','w') as f:
    for row in out: print(json.dumps(row),file=f)
json.dump(diag,open('external.json','w'),indent=1)
