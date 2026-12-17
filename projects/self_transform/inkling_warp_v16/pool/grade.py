"""Recount from frozen, public decisions and the open development key."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
from predict import NAMES, order, digest, packed, save
from score import score, read
from paired import compare,read_arm


def grade(root,votes,truth):
    assert digest(truth.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    t=read(truth)
    q=root/'receipts/queues'
    cache,_,f=read_arm(q,'cache')
    assert votes['private']==cache['small']
    assert set(votes)==set(NAMES)
    scored=score(t,votes)['arms']
    first=[k for _,_,k in order()][:320]
    refs=dict(local=cache['small'],examples=cache['base'],
              retrieval=read_arm(q,'retrieve')[0]['base'],base=read_arm(q,'plain')[0]['base'],
              rules=read(root/'receipts/ordinary/predictions.json')['rule'],
              exploratory=read(root/'consult/sweep.json')['later_guesses'])
    with ZipFile(root/'giant/larger-160.zip') as z:
        refs.update({'larger_'+k:{i:'00' for i in first}|v for k,v in json.loads(z.read('audit.json'))['replies'].items()})
    refs.update({k:v for k,v in votes.items() if k in ('confidence','common')})
    outcomes={}
    for k,w in votes.items():
        n=sum(w[id]==y for id,y in zip(first,f,strict=True))
        r=scored[k]
        outcomes[k]=dict(learning=n,later=r['joint'],total=n+r['joint'],
                         first=r['first'],second=r['second'],by_job=r['jobs'])
    return dict(scores=outcomes,vs={k:compare(w,votes['joint'],t) for k,w in refs.items()},
                prediction_hash=digest(packed(votes)))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    src,truth,dst=map(Path,sys.argv[1:])
    result=grade(Path(__file__).resolve().parents[1],read(src),truth)
    save(dst,result)
    for k,d in result['scores'].items():
        print(k,d['learning'],d['later'],d['total'],d['first'],d['second'])
    for k,d in result['vs'].items():
        print(k,d['gained'],d['lost'],d['up'],d['tied'],d['down'])
