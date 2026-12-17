"""A real archived worker supplies the reference. Mutations below are test fixtures only."""
import copy
from zipfile import ZipFile
import json
from check import trace,ROOT


def test(file):
    with ZipFile(file) as z:
        original=list(map(json.loads,z.read('events.jsonl').splitlines()))
    rows=copy.deepcopy(original)
    source=rows[0]['source']
    # This tests the common event comparison, not the new I/O accounting.
    rows[-1:-1]=[dict(event=tag,at=rows[-1]['at']) for tag in ['budget','oneReady','dropped','unlinked']]
    trace(rows,original,source)
    tests=[('setup','model'),('recall','report'),('settled','context'),('predicted','fields'),
           ('predicted','routes'),('predicted','tag'),('predicted','prefix'),('predicted','proposed.small.scores'),
           ('feedback','label'),('feedback','lesson'),('feedback','stored.signature'),('feedback','results.small.after'),
           ('catalog','digest'),('reimport','history'),('restored','history'),('closed','closes'),
           ('audit','digest'),('released','retained.bufferBytes')]
    for name,path in tests:
        event=next(e for e in rows if e['event']==name)
        keys=path.split('.')
        for key in keys[:-1]:event=event[key]
        k=keys[-1]
        orig=event[k]
        try:
            event[k]='swapped'
            trace(rows,original,source)
        except AssertionError:pass
        else:raise AssertionError((name,path))
        finally:event[k]=orig
    print('Reference comparisons and rejected changes',file.name,len(tests))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    for name in ('direct-practice.zip','direct-history.zip'):test(ROOT/'resident'/name)
