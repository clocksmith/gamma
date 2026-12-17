"""The previous development cutoff, transferred without refitting to five histories."""
from time import perf_counter_ns
import sys,math
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'runner'))
from contrast import recording,METHODS,CHOICES
from prepare import ids,save,read,digest

CUTOFF=1.5


def apply(row,program):
    assert program in CHOICES
    votes=[q for v in row['views']for q in v['fields']]
    initial=row['prediction']
    assert initial==''.join(v['chosen'] for v in votes)
    assert initial in CHOICES
    if row['mode']in ('alone','together'):
        assert len(votes)==2
        pairs=[v['scores']for v in votes]
    else:
        assert len(votes)==1
        logits=votes[0]['scores']
        assert len(logits)==4
        pairs=[[max(l for l,k in zip(logits,CHOICES)if k[p]==v)for v in '01']for p in range(2)]
    for i,r in enumerate(pairs):
        assert len(r)==2 and all(math.isfinite(x)for x in r)
        assert r[int(initial[i])]==max(r)
    use=[abs(a-b)<CUTOFF for a,b in pairs]
    output=''.join((program if u else initial)[j]for j,u in enumerate(use))
    return output,use


def build(folder,code,out):
    assert digest((code/'answers.json').read_bytes())=='c0fa7c24cf2ddc4a03677f6a249467692db72b9f911de70164c2f8ace931d923'
    script=read(code/'answers.json')
    measurement=read(code/'execution.json')
    costs=measurement['measured_ns']
    answer={}
    ledger={}
    for mode in METHODS:
        v,profile,_=recording(folder/('main-'+mode+'.zip'),mode)
        v=v[320:]
        assert [q['id']for q in v]==ids()[320:]
        t=perf_counter_ns()
        routed={q['id']:apply(q,script[q['id']]) for q in v}
        duration=perf_counter_ns()-t
        name='code-if-unsure-'+mode
        answer[name]={u:entry[0]for u,entry in routed.items()}
        update=profile['confirmation_by_job']
        ledger[name]=dict(raw=mode,cutoff=CUTOFF,choices=len(v)*2,
                delegated=sum(sum(flags)for y,flags in routed.values()),
                source_ns=sum(costs['per_item'][320:]),selection_ns=duration,
                start_and_checks_ns=costs['import_and_validation'],source_bytes=measurement['source_bytes'],
                model_ms=profile['total_ms'],confirmation_ms=sum(update.values()),
                coding_s=measurement['preparation_s'],individual_budget_verified=False,
                exceeds_pooled_confirmation_budget=sum(update.values())/1000+measurement['preparation_s']>1200)
    return save(out,dict(answers=answer,ledger=ledger))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    print(build(*map(Path,sys.argv[1:])))
