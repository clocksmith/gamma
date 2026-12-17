"""Choose paths using only feedback predictions. No grading key or later observation is needed."""
import argparse
import json
from pathlib import Path
import math
import sys
import time

from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from chronology import digest,order,packed,TASKS
from verify import FILES,MODES

METHODS=('plain','retrieve','cache')
CHECKS=('both','pair','first','second')


def training(path,name):
    infile=path/(name+'.json')
    assert digest(infile.read_bytes())==FILES[MODES.index(name)]
    feedback=json.loads(infile.read_bytes())['feedback']
    assert len(feedback)==320
    schedule=list(order())
    count=0
    with ZipFile(path/(name+'.zip')) as f,f.open('stream/events.jsonl') as raw:
        for line in raw:
            e=json.loads(line)
            if e['event']!='predicted':continue
            assert count==e['i'] and not e['repeat'] and e['job']==schedule[count][1]
            choice=''.join(q['chosen'] for q in e['fields'])
            fields=[]
            for k,q in enumerate(e['fields']):
                a,b=q['scores']
                assert all(math.isfinite(x) for x in (a,b))
                assert q['chosen']==str(int(b>a))
                p=1/(1+math.exp(a-b))
                fields.append((p-int(feedback[count][k]))**2)
            yield e['job'],(sum(fields),float(choice!=feedback[count]),*fields)
            count+=1
            if count==320:break
    assert count==320


def choose(loss,limit):
    base={j:min(METHODS[:2],key=values.get) for j,values in loss.items()}
    delta={j:loss[j][name]-loss[j]['cache'] for j,name in base.items()}
    priorities=sorted([j for j,d in delta.items() if d>0],key=lambda j:(-delta[j],j))
    for j in priorities[:limit]:
        base[j]='cache'
    return base


def learn(path):
    ledger={k:{j:{m:0.0 for m in METHODS} for j in TASKS} for k in CHECKS}
    for m in METHODS:
        for j,terms in training(path,m):
            for key,term in zip(CHECKS,terms,strict=True):
                ledger[key][j][m]+=term
    choices={k+str(n):choose(rows,n) for k,rows in ledger.items() for n in (0,5,20)}
    fixed=min(METHODS,key=lambda m:sum(ledger['both'][j][m] for j in TASKS))
    return dict(loss=ledger,choices=choices,global_choice=fixed)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('sources',type=Path)
    parser.add_argument('decision',type=Path)
    args=parser.parse_args()
    start=time.perf_counter_ns()
    raw=packed(learn(args.sources))
    with args.decision.open('xb') as f:f.write(raw)
    print(digest(raw),time.perf_counter_ns()-start,'ns')
