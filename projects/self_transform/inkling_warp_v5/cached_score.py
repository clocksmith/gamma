"""Check that no cached answer changed, without the task key."""
from pathlib import Path
import hashlib,json,sys


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def compare(file):
    trace=load(file)
    ref=load('c2.jsonl')
    assert trace[0]['source']==hashlib.sha256(Path('cached.mjs').read_bytes()).hexdigest()
    assert trace[0]['start']==trace[-1]['end'] and trace[-1]['type']=='done'
    assert trace[2]['base']==ref[2]['base']
    cache=next(r for r in trace if r['type']=='cache')
    left=[r for r in ref if r.get('arm')=='prompted']
    right=[r for r in trace if r.get('arm')=='prompted']
    assert len(left)==len(right)==12
    first=load('k1.jsonl')
    assert first[0]['source']==trace[0]['source']
    assert not any(r['type']=='done' for r in first)
    initial=[r for r in first if r['type']=='answer']
    assert len(initial)==10
    assert all((a['id'],a['text'])==(b['id'],b['text']) for a,b in zip(initial,right))
    assert [(x['id'],x['promptTokens']) for x in left]==[(x['id'],x['promptTokens']) for x in right]
    diff=[a['id'] for a,b in zip(left,right) if a['text']!=b['text']]
    reused=[x['cache']['reusedTokens'] for x in right]
    return dict(changed=diff,reuse=reused,eligible=not diff and reused==[0]+[cache['tokens']]*11,
                allocated=max(x['cache']['allocatedBytes'] for x in right),prepare_ms=cache['prepareMs'],
                first_ms=right[0]['ms'],following_ms=[r['ms'] for r in right[1:]],
                total_ms=sum(r['ms'] for r in right))


if __name__=='__main__':
    print(json.dumps(compare(sys.argv[1]),indent=2))
