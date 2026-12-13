"""Verify the parameter receipt and list changes in scored decisions."""
import hashlib, json, struct, math
from pathlib import Path
def data(stem):
    return json.loads(Path('quads/'+stem+'.json').read_text())
fit=data('fit')
raw=Path('quads/adapter.f32').read_bytes()
assert len(raw)==fit['bytes']==21504
assert hashlib.sha256(raw).hexdigest()==fit['sha']
p=struct.unpack('<5376f',raw)
assert all(math.isfinite(v) for v in p) and abs(sum(x*x for x in p[:3072])-1)<1e-5
assert len(fit['history'])==12 and abs(fit['check']['finite_difference']/fit['check']['slope']-1)<.03
preds=data('preds')
key={row['id']:row for row in data('validation-key')}
cases={row['id']:row['text'] for row in data('validation-cases')}
assert set(cases)==set(key)
arms={arm:{v['id']:'YES' if v['margin']>0 else 'NO' for v in preds if arm==v['arm']} for arm in ['q','fp','rank1']}
assert all(set(col)==set(key) for col in arms.values())
diff=[]
for i,r in sorted(key.items()):
    vals={k:v[i] for k,v in arms.items()}
    if len(set(vals.values()))>1:
        diff.append(dict(id=i,text=cases[i],variant=r['variant'],answers=r['answers'],gold=r['gold'],**vals))
print(json.dumps(diff,indent=2))
