"""Per-question accounting. All questions, including padded events, must be present."""
from pathlib import Path
import json
paths=json.loads(Path('facts/layout.json').read_text())
trace=[json.loads(line) for line in Path('facts/trace.jsonl').read_text().splitlines()]
ref=[json.loads(line) for line in Path('trace.jsonl').read_text().splitlines()]
assert trace[0]['threads']==6 and trace[0]['version']==ref[0]['version']
assert [x['sha'] for x in trace if 'sha' in x]==[x['sha'] for x in ref if 'sha' in x]
assert len(trace)==5+sum(map(len,paths.values()))
measures=('n','tokens','nodes','seconds')
out={}
for k,rows in paths.items():
    events=[r for r in trace if r.get('task')==k]
    for j,(r,l) in enumerate(zip(events,rows,strict=True)):
        assert j==r['batch'] and l['longest']<=512 and r['seconds']>0
        assert all(r[name]==l[name] for name in measures[:3])
    refs=[r for r in ref if r.get('task')==k and r['split']=='val' and r['arm']=='q16']
    def totals(es):return {m:sum(r[m] for r in es) for m in measures}
    a,b=totals(events),totals(refs)
    out[k]=dict(facts=a,direct=b,ratio={m:a[m]/b[m] for m in measures})
assert sum(rec['facts']['n'] for rec in out.values())==416
print(json.dumps(dict(tasks=out,peak_reported_kib=max(r['rss_kib'] for r in trace)),indent=2))
