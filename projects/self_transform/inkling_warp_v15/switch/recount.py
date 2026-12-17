"""Offline kit. Regrade the decoded answers with Python's standard library."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from

ROOT = Path(__file__).resolve().parent
FILES = ROOT/'files'
EVIDENCE = ROOT/'evidence'


def load(name):
    return json.loads((EVIDENCE/name).read_bytes())


def audit():
    for line in (ROOT/'sha256.txt').read_text().splitlines():
        digest, name = line.split('  ', 1)
        assert sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    r = json.loads((FILES/'registry.json').read_text())
    assert sha256((FILES/'rank1.wgsl').read_bytes()).hexdigest() == r['kernel']
    masks = {}
    for key,digest in r['skills'].items():
        b = (FILES/(key+'.bin')).read_bytes()
        assert len(b)==12740 and b.startswith(b'S16P'+bytes.fromhex(r['model']+r['kernel']))
        assert sha256(b).hexdigest()==digest and sha256(b[:-32]).digest()==b[-32:]
        masks[key] = ''.join(str(int(any(unpack_from('<fff',b,12132+12*j)))) for j in range(48))
    journal = [json.loads(x) for x in (EVIDENCE/'events.jsonl').read_bytes().splitlines()]
    def events(kind):
        return [x for x in journal if x['event']==kind]
    assert events('setup')[0]['model']==r['model'] and journal[-1]['event']=='complete'
    assert Counter(x['status'] for x in events('observed'))=={'cancelled':1,'completed':184}
    assert [x['digest'] for x in events('audit')]==[events('loaded')[0]['bank']]*2
    outputs = events('output')
    for x in outputs:
        keys = r['sets'][x['mode']]
        assert x['ids']==['sha256:'+r['skills'][k] for k in keys]
        assert x['counts']==[masks[k] for k in keys]
        assert x['visits']==48*x['n']
    for mode,after in [('middle','remove-write'),('write','remove-middle'),('plain','restored')]:
        a,b = [x for x in outputs if x['mode']==mode and x['phase'] in ('initial',after)]
        assert all(a[k]==b[k] for k in ('tokens','logits','routes','firstHash'))
    start, cancel, public, end = events('recall')
    assert start['report']==cancel['report']==end['report']
    assert [x['chosen'] for x in public['report']]==['unit','local']
    assert all(x['signature']==events('context')[0]['signature'] for x in events('clean')+events('return'))
    print('Checked',len(masks),'files, both removals, cancellation, restored state and expert bank digests.')


def recount():
    import sys
    sys.path.insert(0,str(EVIDENCE))
    import referee, plain
    assert load('author.json')==referee.answers()
    questions = load('requests.json')
    checks = load('scores.json')['results']
    rows = load('answers.json')
    indexed = {(x['mode'],x['id']):x for x in rows}
    assert len(indexed)==len(rows)==len(questions)*len(checks)
    print('method          search    code    both')
    for mode,expected in checks.items():
        total=Counter()
        for q in questions:
            row=indexed[mode,q['id']]
            if mode=='application':
                assert plain.search(q['search'])==row['action'] and plain.code(q['code'])==row['text']
            if mode=='per_task':
                assert row['action']==indexed['find',q['id']]['action']
                assert row['text']==indexed['write',q['id']]['text']
            got=referee.grade(q['id'], row['action'], row['text'], row['ended'])
            got['both']=got['search'] and got['code']
            assert all(row[k]==v for k,v in got.items())
            total.update(got)
        assert all(expected[k]==v for k,v in total.items())
        print(f"{mode:16s} {total['search']:4d}/8 {total['code']:5d}/8 {total['both']:5d}/8")


if __name__=='__main__':
    if not __debug__: raise SystemExit('Enable assertions for verification')
    audit()
    recount()
