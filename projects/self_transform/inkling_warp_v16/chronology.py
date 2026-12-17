"""Create a reproducible correction stream. Keep evaluation labels outside the learner."""
from __future__ import annotations
import json
from pathlib import Path
import re
import sys
from hashlib import sha256

JOBS = '2456626d946e8e7346e3a37e1a92d02d900fb15d6d897bd7a6579e00fbcaab3e'
SALT = 'inkling.local/stream-day-01.20261217'
PERSONAL = 16
TOTAL = 24
TASKS = tuple(f'j{k:02d}' for k in range(1,21))


def digest(data):
    return sha256(data).hexdigest()


def packed(x):
    return (json.dumps(x, separators=(',',':'), ensure_ascii=False, allow_nan=False, sort_keys=True)+'\n').encode()


def key(*parts):
    return digest(packed((SALT, *parts)))


def order():
    rows = {j: sorted((f'{j}-{i:02d}' for i in range(1,TOTAL+1)),
                      key=lambda r:key('item', r)) for j in TASKS}
    mix = []
    for turn in range(TOTAL):
        jobs = sorted(TASKS, key=lambda j:key('interleave', turn, j))
        if mix and mix[-1][1] == jobs[0]:
            jobs = jobs[1:] + jobs[:1]
        mix.extend((turn, j, rows[j][turn]) for j in jobs)
    assert len(set(r for _,_,r in mix)) == len(mix) == 480
    assert all(l[1]!=r[1] for l,r in zip(mix,mix[1:]))
    return mix


def prepare(jobs, items, keyfile, out):
    assert digest(jobs.read_bytes()) == JOBS
    public = json.loads(jobs.read_bytes())
    assert [r['id'] for r in public]==list(TASKS)
    for j in public:
        assert set(j) == {'id','questions','title'}
        assert len(j['questions']) == len(set(j['questions'])) == 2
        for field in [j['title'],*j['questions']]:
            assert isinstance(field,str) and field.strip() and '<|' not in field
    examples=json.loads(items.read_bytes())
    req = {r['id']:r for r in examples}
    assert len(req)==len(examples)
    assert len({re.sub(r'\W','',r['text'].casefold()) for r in examples}) == len(req)
    truth=json.loads(keyfile.read_bytes())
    stream=order()
    assert {r for _,_,r in stream}==set(req)==set(truth)
    inputs=[]
    test={}
    for turn, job, rid in stream:
        x = req[rid]
        assert set(x)=={'id','job','text'} and x['job']==job
        assert isinstance(x['text'],str) and '<|' not in x['text'] and x['text'].strip()
        p = dict(**x,turn=turn)
        assert isinstance(truth[rid],str) and re.fullmatch(r'[01]{2}',truth[rid])
        if turn < PERSONAL:
            p['after']=truth[rid]
        else:
            test[rid]=truth[rid]
        inputs.append(p)
    assert len(test)==160
    out.mkdir(exist_ok=False)
    for name, payload in [('jobs', public),('stream', inputs),('truth', test)]:
        data=packed(payload)
        (out/(name+'.json')).write_bytes(data)
        print(name,len(payload),len(data),digest(data))


if __name__ == '__main__':
    if not __debug__:raise SystemExit('enable assertions')
    if len(sys.argv)==1:
        trace = order()
        print(len(trace),len(set(i[1] for i in trace)), digest(packed(trace)))
    else:
        prepare(*(Path(p) for p in sys.argv[1:]))
