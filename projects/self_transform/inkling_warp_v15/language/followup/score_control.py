"""Each primary unit is a request, even when scored at eight settings."""
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from statistics import median

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from referee import Spec,truth


def load(path):
    return json.loads((ROOT/path).read_bytes())


def validate():
    for path in ('CODE.sha256','TEXT.sha256'):
        for line in (ROOT/path).read_text().splitlines():
            sig,name=line.split()
            assert sha256((ROOT/name).read_bytes()).hexdigest()==sig
    assert not {x['text'] for x in load('requests.json')}&{x['text'] for x in load('../requests.json')}


def assess(rows,ids,key,n):
    exact=all_correct=unsafe=0
    misses=[]
    for i,id in enumerate(ids):
        correct=0
        for j,expected in enumerate(key[id]):
            row=rows[8*i+j]
            assert len(key[id])==8 and row['id']==id and row['j']==j
            if row[n]==expected:
                correct+=1
            else:
                misses.append([id,j,row[n],expected])
                unsafe+=row[n].startswith('run ') and expected in ('ask','stop')
        all_correct+=correct==8
        exact+=correct
    return dict(calls=exact,complete=all_correct,on_hold=unsafe,misses=misses,
                median_ms=round(median(x[n+'Ms'] for x in rows),5))


def study(fresh,write):
    prefix='' if fresh else '../'
    cases=load(prefix+'requests.json')
    ids=[e['id'] for e in cases]
    assert len(ids)==len(set(ids))==(32 if fresh else 64)
    assert all(set(e)=={'id','text'} for e in cases)
    out=ROOT/('new.json' if fresh else 'grid.json')
    cmd=['node',str(ROOT/'route.mjs'),str(ROOT/(prefix+'requests.json'))]
    record=json.loads(subprocess.check_output(cmd))
    if write:
        with out.open('x') as f:
            json.dump(record,f,separators=(',',':'))
            f.write('\n')
    rows=load(out)['rows']
    assert len(rows)==8*len(cases)==len(record['rows'])
    for p,r in zip(record['rows'],rows,strict=True):
        assert all(p[k]==r[k] for k in ['id','j','ordinary','revised'])
    if fresh:
        gold={who:{k:truth(Spec(**v)) for k,v in load(who+'.json').items()} for who in ['author','judge']}
    else:
        gold={'author':{q['id']:q['truth'] for q in load('../author.json')}}
        gold['judge']={k:truth(Spec(**v)) for k,v in load('../labels.json').items()}
    assert all(set(a)==set(ids) for a in gold.values())
    diffs=[id for id in ids if gold['author'][id]!=gold['judge'][id]]
    scores={who:{n:assess(rows,ids,key,n) for n in ['ordinary','revised']} for who,key in gold.items()}
    return {'differences':diffs,'scores':scores}


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    start=perf_counter()
    validate()
    write=sys.argv[1:]==['write']
    summary={name:study(name=='new',write) for name in ['grid','new']}
    assert perf_counter()-start < 60
    f=ROOT/'outcomes.json'
    if write:
        with f.open('x') as h: h.write(json.dumps(summary,sort_keys=True,indent=2)+'\n')
    assert load(f)==summary
    for k,v in summary.items():
        print(k,'different',len(v['differences']))
        for w,g in v['scores'].items():
            print(w,[(n,r['complete'],r['calls'],r['on_hold']) for n,r in g.items()])
