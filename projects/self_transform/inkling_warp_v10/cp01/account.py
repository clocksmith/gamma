from pathlib import Path
import json,sys,math
sys.path.insert(0,'..')
from ordering import compare
read=lambda p:json.loads(Path(p+'.json').read_text())
data=read('data')
scores=[json.loads(x) for x in Path('scores.jsonl').read_text().splitlines()]
events=[json.loads(x) for x in Path('trace.jsonl').read_text().splitlines()]
assert len(events)==29 and events[0]['threads']==6
assert [e['site'] for e in events if e['event']=='fp16']==[17,23]
lat=[e for e in events if e['event']=='lattice']
assert [e['site'] for e in lat]==[17,23] and all(e['scale_bytes']==9216 for e in lat)
tasks=read('tasks')
order=compare({k:[r for r in data if r['task']==k and r['split']=='val'] for k in tasks},'scores.jsonl',['fp16','q16'])
cost={}
for arm,split in [('fp16','val'),('q16','fit'),('q16','val')]:
    es=[e for e in events if e.get('arm')==arm and e['split']==split]
    assert len(es)==8 and {(e['task'],e['offset']) for e in es}=={(k,i) for k in tasks for i in (0,16)}
    cost[arm+'_'+split]=dict(tokens=sum(e['tokens'] for e in es),nodes=sum(e['nodes'] for e in es),
                               seconds=sum(e['elapsed'] for e in es if e['offset']==16))
assert cost['fp16_val']['tokens']==cost['q16_val']['tokens']
val=read('verdict')
assert val['blind_locked']
m={(r['id'],r['arm']):r['margin'] for r in scores}
for k,r in order.items():
    rows=[x for x in data if x['split']=='val' and x['task']==k]
    pairs=[(m[x['id'],'fp16'],m[x['id'],'q16']) for x in rows]
    r['changed']=sum((a>0)!=(b>0) for a,b in pairs)
    r['max_logit_difference']=max(abs(a-b) for a,b in pairs)
    for arm in ('fp16','q16'):
        assert r[arm]['complete']==val['tasks'][k]['arms'][arm]['complete_pairs']
    intercept=val['tasks'][k]['q16_fit_intercept']
    residual=sum(1/(1+math.exp(-m[x['id'],'q16']-intercept)) for x in data if x['split']=='fit' and x['task']==k)-16
    assert abs(residual)<1e-8
print(json.dumps(dict(cost=cost,peak_reported_rss_kib=max(e['rss_kib'] for e in events),tasks=order),indent=2))
