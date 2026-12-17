"""An optimistic ceiling on exact two-bit search using existing constrained logits."""
from decimal import Decimal, localcontext
from math import exp, log1p
from pathlib import Path
from zipfile import ZipFile
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from chronology import digest,order,packed
from verify import choice
from score import read
from paired import read_arm


def possible(a,b):
    # a and b are absolute score gaps. The first is greedy and the second follows it.
    assert a>=0 and b>=0
    margin=a-log1p(exp(-b))
    with localcontext() as c:
        c.prec=60
        pa=1/(1+(-Decimal.from_float(a)).exp())
        pb=1/(1+(-Decimal.from_float(b)).exp())
        test=(1-pa)>pa*pb
        assert (margin<0)==test and abs(margin)>1e-10
    return test,abs(margin)


def count(root,truth_path):
    assert digest(truth_path.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    truth=read(truth_path)
    out={}
    for mode in ('plain','cache','retrieve'):
        src=root/(mode+'.zip')
        original,_,_=read_arm(root,mode)
        with ZipFile(src) as z:
            events=[e for e in map(json.loads,z.read('stream/events.jsonl').splitlines())
                    if e['event']=='predicted' and not e['repeat']]
        assert len(events)==480
        yes=[]
        boundaries=[]
        correct=0
        omitted=0
        for i,(e,(turn,j,k)) in enumerate(zip(events,order(),strict=True)):
            assert e['i']==i and e['job']==j
            pair=''.join(choice(y,['0','1']) for y in e['fields'])
            assert pair==original['base'][k] and len(pair)==2
            gaps=[abs(y['scores'][1]-y['scores'][0]) for y in e['fields']]
            candidate,dist=possible(*gaps)
            if turn<16:
                omitted+=int(candidate)
                continue
            boundaries.append(dist)
            correct+=int(pair==truth[k])
            if candidate:
                yes.append(dict(key=k,job=j,gaps=gaps,original=pair,truth=truth[k],
                    greedy_correct=pair==truth[k],can_fix=pair[0]!=truth[k][0]))
        can=sum(row['can_fix'] for row in yes)
        assert len(boundaries)==160
        out[mode]=dict(archive=digest(src.read_bytes()),original=correct,feedback_eligible=omitted,
                later_eligible=len(yes),originally_correct=sum(r['greedy_correct'] for r in yes),
                possibly_fixed=can,ceiling=correct+can,least_distance=min(boundaries),eligible=yes)
    return out


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    assert possible(0.,0.)[0] and not possible(1.,0.)[0]
    tallies=count(ROOT/'receipts/queues',Path(sys.argv[1]))
    with Path(sys.argv[2]).open('xb') as f:f.write(packed(tallies))
    for mode,row in tallies.items():
        print(mode,{k:v for k,v in row.items() if k not in ('archive','eligible')})
