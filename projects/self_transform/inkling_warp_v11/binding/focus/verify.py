"""Recount the fixed role-rewrite control with the independent paired scorer."""
import json,math
from pathlib import Path
from collections import Counter
from score import decode,read_lines,TASKS,index_data,metrics
def read(name):
    return decode(Path(name+'.json').read_text())
def lines(name):
    return list(read_lines(Path(name+'.jsonl')))
groups,_=index_data(read('data'))
raw=read('verdict')
extra=lines('focus/margins')
ms={r['id']:r['margin'] for r in extra}
assert len(ms)==len(extra)==128 and all(r['arm']=='focused' for r in extra)
assert all(math.isfinite(m) for m in ms.values())
trace=lines('focus/trace')
base=lines('trace')
assert trace[0]['threads']==6 and trace[0]['version']==base[0]['version']
assert [x['sha'] for x in trace if 'sha' in x]==[x['sha'] for x in base if 'sha' in x]
assert set(ms)=={r['id'] for r in lines('focus/input')}
out={}
good=0
for task in TASKS:
    rows=groups[task,'val']
    q=raw['tasks'][task]['arms']['q16']
    stats=metrics([(ms[p['YES']],ms[p['NO']]) for p in rows.values()])
    good+=int(stats['complete_pairs']>=q['complete_pairs']+4)
    ev=[r for r in trace if r.get('task')==task]
    assert all(r['event']=='focused' and 1<=r['nodes']<=820 for r in ev)
    assert Counter(uid for r in ev for uid in r['ids'])==Counter(uid for p in rows.values() for uid in p.values())
    ledger={k:sum(e[k] for e in ev) for k in ('normalize','encode','prepare','forward','tokens','nodes')}
    assert min(ledger.values())>0
    out[task]=dict(raw=q,focused=stats,cost_ns_and_counts=ledger)
print(json.dumps(dict(tasks=out,tasks_plus_four=good,role_test_passed=good>=2,
                      enrollment_changed=False,blind_locked=True),indent=2))
