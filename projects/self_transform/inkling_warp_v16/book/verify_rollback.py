"""Recheck how often two requests remain independent when one lesson changes.
Input is the OPEN, complete trial already verified by book/audit.py."""
from pathlib import Path
import json
import sys
from statistics import median

def check(data,truth):
    seen={}
    learned={}
    tests=[]
    active={}
    travel=[]
    latest={}
    for x in data:
        if x['event']=='learn':
            learned[x['i']]=x['label']
            latest[x['job']]=x['i']
        if x['event']=='revision':
            assert x['op']==('redo' if active else 'undo')
            if x['op']=='undo':
                active[x['job']]=x['result']['approval']
            else:
                assert x['prior']['approval']==active.pop(x['job'])
        if x['event']!='answer':continue
        changed=[]
        for i,r in zip(x['indices'],x['results'],strict=True):
            fields=('job','base','prediction','outputs','scores','samples','visits','version')
            if x['kind'] in ('teach','apply'):
                assert i==len(seen) and not active
                seen[i]=r
                if i>=320:travel.append(r['load'])
            else:
                assert all(r[k]==seen[i][k] for k in fields)
                if x['kind']=='changed':
                    assert len(active)==1
                    if r['job'] in active:
                        assert i==latest[r['job']] and r['version']==active[r['job']]
                        changed.append('previous')
                    else:
                        assert i>=320
                        changed.append('partner')
        if changed:
            assert sorted(changed)==['partner','previous']
            tests.append(next(iter(active)))
    assert len(tests)==len(set(tests))==20 and not active and len(seen)==480
    assert len(truth)==160 and list(learned)==list(range(320))
    def counts(ii,expected):
        return {k:sum(seen[i][k]==answer for i,answer in zip(ii,expected,strict=True))
                for k in ['base','prediction']}
    return dict(verified=len(tests),earlier=counts(range(320),list(learned.values())),
        later=counts(range(320,480),truth),history_load_ms=median(travel))

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run,ledger=map(Path,sys.argv[1:])
    data=[json.loads(line) for line in (run/'events.jsonl').read_text().splitlines()]
    truth=json.loads((ledger/'truth.json').read_bytes())
    ids=json.loads((ledger/'stream.json').read_bytes())
    print(check(data,[truth[x['id']] for x in ids[320:]]))
