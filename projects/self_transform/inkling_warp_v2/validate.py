"""Verify disjointness and exact template before sending any messages."""
import json
from pathlib import Path

V1 = Path('../inkling_warp_v1')
def rows(p):
    return [json.loads(line) for line in p.read_text().splitlines()]

def verify():
    old = rows(V1/'fresh/prompts.jsonl')
    for p in (V1/'first').glob('*/*.jsonl'):
        old.extend(rows(p))
    seen = {r['messages'][1]['content'] for r in old}
    system = rows(V1/'first/strict-range-string/train.jsonl')[0]['messages'][0]
    prompts = rows(Path('fresh/prompts.jsonl'))
    keys = json.loads(Path('fresh/cases.json').read_bytes())
    assert len(prompts) == len(keys) == len({r['id'] for r in prompts}) == 56
    for r, case in zip(prompts, keys):
        assert set(r)=={'id','task','messages'} and all(r[k]==case[k] for k in r)
        s,u = r['messages']
        content = u['content']
        assert u['role']=='user' and content not in seen
        seen.add(content)
        if r['task']=='retention':
            continue
        assert s == system
        x=json.loads(content)
        assert list(x)==['name','shard','offset','storedBytes','dtype','shape']
        assert json.dumps(x,separators=(',',':'))==content
        assert 2*x['shape'][0]*x['shape'][1]==x['storedBytes']
        assert case['expected']==f"bytes={x['offset']}-{x['offset']+x['storedBytes']-1}"
    for task,n in [('strict-range-string',24),('tensor-byte-range',24),('retention',8)]:
        assert sum(r['task']==task for r in prompts)==n

if __name__=='__main__':
    assert __debug__
    verify()
