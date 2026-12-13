from tail import *
item='missing-5-1'
data=tapes('item.log')
orig=[r for r in log if r['type']=='eval' and r['id']==item]
assert [r['answer'] for r in orig if r['arm']=='retrieve']==['YES']
native={r['arm']:r['scores'][0]-r['scores'][1] for r in orig}
x=data[item]
k=x[0]
a,b,meta,digest=read_adapter('adapter.bin')
assert digest==next(v['checksum'] for v in log if v['type']=='on' and v['id']=='missing/lora/1')
cases={v['id']:v for v in json.load(open('cases.json'))}
fit=[v for v in log if v['type']=='tail' and v['id'].startswith('missing-')]
import base64
pos=t.stack([t.frombuffer(bytearray(base64.b64decode(v["key"])),dtype=t.float32) for v in map(json.loads,open("raw1.jsonl")) if v["type"]=="decision" and v["id"].startswith("missing-") and cases[v["id"]]["gold"]=="YES"])
assert len(pos)==4
P=k@W.T
obs={}
def add(name,p):
    obs[name]=forward(x,p)
def linear(v):
    return P+(k@v)[:,None]*b
add('q',P)
obs['retrieve']=forward(data['retrieve'],data['retrieve'][0]@W.T)
add('constant',P+(pos@a).mean()*b)
add('linear_activation',linear(a))
add('merged',k@(W+t.outer(b,a)).T)
stamps=json.load(open('delta.json'))
cols=stamps['missing-translation']['cols']
sparse=t.zeros_like(a)
sparse[cols]=a[cols]
add('selected',linear(sparse))
add('remainder',linear(a-sparse))
add('selected_equal_norm',linear(sparse*a.norm()/sparse.norm()))
for arm in ('translation','rotation','sine','sineOnly'):
    tag='missing-'+arm
    stamp=stamps[tag]
    assert stamp['cols']==cols
    raw=Path(tag+'.delta').read_bytes()
    assert sha(raw)==stamp['sha']
    delta=t.frombuffer(bytearray(raw),dtype=t.float32).view(2304,88)
    add(arm,P+k[:,cols]@delta.T)
def compare(m,n):
    ref=obs[n][1]
    return {u:float((obs[m][1][u]-v).norm()/v.norm()) for u,v in ref.items()}
pairs=[('merged','linear_activation'),('translation','selected_equal_norm'),('sine','translation'),('sine','rotation'),('sineOnly','translation'),('linear_activation','q')]
print(json.dumps(dict(item=item,adapter_sha=digest,metadata=meta,native=native,
  cpu={u:v[0] for u,v in obs.items()},relative={m+' vs '+n:compare(m,n) for m,n in pairs},
  captured=float(sparse.square().sum()/a.square().sum()),
  last_dot={n:float(k[-1]@v) for n,v in [('full',a),('selected',sparse),('remainder',a-sparse)]}),indent=2))
