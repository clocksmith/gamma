"""Check an early solver manifest against original temporal boundary and final compiled files."""
from zipfile import ZipFile
from hashlib import sha256
from pathlib import Path
from chronology import digest,packed
import json
import sys


def inspect(home,name):
    assert name in ('cache','retrieve')
    pin=home/'portable/feedback'
    index=pin/(name+'.json')
    h=json.loads(index.read_bytes())
    bundle=home/'receipts/queues'/(name+'.zip')
    pack=home/'receipts/queues'/(name+'.json')
    assert h['input_sha256']==digest(pack.read_bytes())
    assert h['queue']==name and h['feedback_cases']==320 and h['case_bytes']==110592
    with ZipFile(bundle) as f:
        lst=f.read('compiled/files.sha256')
        assert lst==(pin/(name+'.sha256')).read_bytes() and digest(lst)==h['record_sha256']
        fit=f.read('compiled/ledger.json')
        assert digest(fit)==h['ledger_sha256']
        ref=json.loads(fit)
        assert ref['observations']==h['feedback_sha256'] and ref['examples']==320
        assert ref['observations_bytes']==h['feedback_cases']*h['case_bytes']
        assert json.loads(f.read('replay/other-runtime.json'))==h['initial_loader']
        hh={v.split('  ')[1]:v.split('  ')[0] for v in lst.decode().splitlines()}
        assert len(hh)==201
        for key,val in hh.items():
            if key.endswith('.f64'):
                assert ref['jobs'][key[:-4]]['real']==val
            else:
                assert digest(f.read('compiled/'+key))==val
        events=list(map(json.loads,f.read('stream/events.jsonl').splitlines()))
        assert sum(e['event']=='checkpoint' for e in events)==1
        split=next(i for i,e in enumerate(events) if e['event']=='checkpoint')
        assert sum(e['event']=='predicted' for e in events[:split])==320
        assert sum(e['event']=='predicted' for e in events[split:])==180
        assert all(e['label'] is None for e in events[split:] if e['event']=='feedback')
        print(name, 'early commit and final programs match',len(hh),h['ledger_sha256'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    inspect(Path(sys.argv[1]),sys.argv[2])
