"""Independent arithmetic from archived data, including binding to the trace."""
from pathlib import Path
from hashlib import sha256
import json,struct,math
old=Path('../inkling_warp_v10')
def read(name):
    return json.loads((old/(name+'.json')).read_text())
rows=read('train')
validation=read('validation')
logs=list(map(json.loads,(old/'mapped.jsonl').read_text().splitlines()))
records=list(map(json.loads,Path('archive/trace.jsonl').read_text().splitlines()))
assert len(records)==4 and records[0]['event']=='loaded'
out={}
for name,items in rows.items():
    updates=[e for e in logs if e['event']=='update' and e['task']==name]
    assert [e['step'] for e in updates]==[0,1,2]
    raw=(old/(name+'.f32')).read_bytes()
    assert sha256(raw).hexdigest()==next(e['sha'] for e in logs if e['event']=='frozen' and e['task']==name)
    weights=struct.unpack('<64512f',raw)
    peaks=[max(map(abs,weights[i+12288:i+21504])) for i in range(0,64512,21504)]
    assert all(a==0 and b>0 for a,b in updates[0]['grads'].values())
    assert all(min(pair)>0 for pair in updates[1]['grads'].values())
    m=next(e['margins'] for e in records if e.get('task')==name)
    assert {x['id'] for x in items}==set(m)
    signed=[m[x['id']]*(1 if x['gold']=='YES' else -1) for x in items]
    loss=sum(math.log1p(math.exp(-s)) for s in signed)/len(items)
    pairs={(x['pair'],x['gold']):m[x['id']] for x in items}
    ordered=sum(pairs[i,'YES']>pairs[i,'NO'] for i in range(4))
    def matched(xs):
        return {j for r in xs for k,j in r['matches'] if k==name}
    out[name]=dict(A0_norms=[a for a,b in updates[0]['grads'].values()],
        B0_norms=[b for a,b in updates[0]['grads'].values()],B_max_absolute_by_site=peaks,
        before_step3=updates[-1]['loss'],after_step3=loss,better_than_constant_half=loss<math.log(2),
        ordered=ordered,correct=sum(s>0 for s in signed),fit_ok=loss<.35 and ordered==4,
        fit_rules=sorted(matched(items)),validation_only_rules=sorted(matched(validation[name])-matched(items)))
print(json.dumps(out,indent=2))
