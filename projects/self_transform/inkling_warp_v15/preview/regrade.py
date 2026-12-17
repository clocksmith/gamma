"""Offline recount using saved GPU choices. A local kit also runs all the reader files."""
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import subprocess

from adjudicate import CHECKS, score
from checker import classify
from names import distinct

HERE = Path(__file__).resolve().parent
RUN = HERE/'receipts'


def load(path):
    return json.loads(path.read_bytes())


def pin(path, digest):
    assert sha256(path.read_bytes()).hexdigest() == digest, path


def regrade():
    for line in (HERE/'EVIDENCE.sha256').read_text().splitlines():
        h, name = line.split()
        pin(HERE/name, h)
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h, name = line.split()
        if not name.startswith('../'):
            pin(HERE/name, h)
    rows = load(HERE/'requests.json')
    target = load(HERE/'judge.json')
    assert target == load(HERE/'author.json')
    ids = [x['id'] for x in rows]
    assert len(set(ids)) == len(ids) == 64
    base = load(RUN/'controls.json')
    def check(app):
        return classify(app['record'], app['question'], app['draft'])
    assert base['code'] == {x['id']:check(x) for x in rows}
    neighbors = json.loads(subprocess.check_output(['node',str(HERE/'controls.mjs'),
                                                   str(RUN/'inputs.json')]))['cases']
    for n in ['one','three','five']:
        assert base[n] == dict(zip(ids, (e[n] for e in neighbors), strict=True))
    events = [json.loads(line) for line in (RUN/'preview/events.jsonl').read_bytes().splitlines()]
    assert events[-1]['event']=='complete'
    reader = events[0]['model']
    seen = set()
    for event in events:
        if event['event']!='review':
            continue
        arm, i = event['arm'], event['i']
        assert 0<=i<len(rows) and ((arm,i) in seen)==event['repeat']
        seen.add((arm,i))
        votes = []
        for field in event['fields']:
            a,b = field['scores']
            assert isfinite(a) and isfinite(b)
            votes.append(str(int(b>a)))
        assert ''.join(votes) == base[arm][ids[i]]
        if arm=='retrieve':
            assert event['chosen']==neighbors[i]['neighbors'][:4]
    assert len(seen)==4*len(rows)
    ordinary = load(RUN/'ordinary.json')
    pin(RUN/'controls.json',ordinary['controls_sha256'])
    assert ordinary['quality']=={k:score(rows,target,p) for k,p in base.items()}
    result = ordinary
    decisions = dict(base)
    if ordinary['fit_allowed']:
        files = RUN/'files'
        result = load(RUN/'scores.json')
        decisions = load(files/'all.json')
        assert all(decisions[k]==p for k,p in distinct(base).items())
        trace = load(files/'trace.json')['scores']
        plan = load(files/'fit.json')
        assert set(trace)==set(plan['files'])
        for method, table in trace.items():
            for skill in CHECKS:
                pin(files/method/(skill+'.rvp'),plan['files'][method][skill]['sha256'])
            for key, values in zip(ids,table,strict=True):
                assert len(values)==4 and all(map(isfinite,values))
                assert decisions[method][key]==''.join(str(int(x>=0)) for x in values)
        for key in ids:
            assert decisions['mixed'][key]==''.join(decisions[a][key][i] for i,a in enumerate(plan['mixed']))
        states = files/'features.f32'
        if states.exists():
            pin(states,result['review']['ordered_sha256'])
            run = json.loads(subprocess.check_output(['node', str(HERE/'readout.mjs'), reader,
                                  str(files), str(states), ','.join(trace)]))
            assert run['scores']==trace and len(run['changes'])==len(ids)
            print('Recomputed every binary reader and all 1,024 changes on the saved draft states.')
        else:
            print('Reading signed scores from the trace. The local kit adds state vectors for numerical replay.')
    assert result['quality'].keys()==decisions.keys()
    print('                    All   Pairs   Supported Responsive Disclosed Completed')
    for name, guesses in sorted(decisions.items()):
        s = score(rows,target,guesses)
        assert all(result['quality'][name][k]==v for k,v in s.items())
        print(f"{name:17s}{s['case_exact']:5} {s['group_exact']:7}",
              ''.join(f"{s['per_check_correct'][k]:10}" for k in CHECKS))
    print('Drafts and related pairs are counted out of 64 and 32. Development only.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python assertions')
    regrade()
