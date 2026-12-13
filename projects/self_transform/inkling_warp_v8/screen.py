import json, hashlib
from pathlib import Path
log=list(map(json.loads,open('raw1.jsonl')))
assert log[0]['source']==hashlib.sha256(Path('screen.mjs').read_bytes()).hexdigest()
assert log[0]['start']==log[-1]['end']
answers=[r for r in log if r['type']=='decision']
fit=[r for r in json.load(open('cases.json')) if r['part']=='fit']
assert len(fit)==len(answers)==32
counts={}
for r,a in zip(fit,answers):
    assert r['id']==a['id'] and ('YES' if a['scores'][0]>a['scores'][1] else 'NO')==a['answer']
    counts.setdefault(r['t'],0)
    counts[r['t']]+=r['gold']==a['answer']
print(json.dumps(dict(fit=counts,eligible=all(.2<=n/8<=.6 for n in counts.values()))))
