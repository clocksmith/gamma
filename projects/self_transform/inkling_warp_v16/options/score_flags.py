"""Check recorded decisions separately and price missed errors at every review rate."""
from pathlib import Path
from decimal import Decimal,localcontext
from hashlib import sha256
import json,sys
from zipfile import ZipFile
from bounds import PATHS,ROOT,LEDGER


def recount(indices,labels,rows,rule):
    pass_through=set(i for i in indices if rows[i][rule])
    mistakes=set(i for i in indices if labels[i]!=rows[i]['answer'])
    escaped=mistakes&pass_through
    total=len(indices)
    table=dict(n=total,original_correct=total-len(mistakes),admitted=len(pass_through),
       wrong_admitted=len(escaped),correct_admitted=len(pass_through)-len(escaped),
       review=total-len(pass_through),errors_marked=len(mistakes-escaped),
       perfect_review_ceiling=total-len(escaped),
       affected=sorted(set(rows[i]['job'] for i in escaped)),errors=sorted(escaped))
    assert table['original_correct']+table['errors_marked']==table['perfect_review_ceiling']
    return table


def score(root,files):
    truth,forecasts=files
    raw=(root/'ledger/comparison.json').read_bytes()
    assert sha256(raw).hexdigest()==LEDGER
    data=json.loads(raw)
    assert sha256(truth).hexdigest()==data['truth']
    assert sha256(forecasts).hexdigest()=='c44e2086010df2b8e892ff1d2e8a089090286b80a6287ad8515544877d4cc518'
    target=json.loads(truth)
    assert len(target)==160
    result={}
    known=None
    for arm,f in json.loads(forecasts).items():
        file=root/PATHS[arm]
        assert sha256(file.read_bytes()).hexdigest()==f['inputs']
        with ZipFile(file) as z:
            events=list(map(json.loads,z.read('events.jsonl' if 'events.jsonl' in z.namelist() else 'stream/events.jsonl').splitlines()))
        early=[x['label'] for x in events if x['event']=='feedback' and x['label'] is not None and not x['repeat']]
        if known is None:known=early
        assert early==known and len(early)==320
        expected=early+[target[k] for k in data['order']]
        rows=f['rows']
        assert len(rows)==480 and f['record_bytes']==240
        raw=[v for v in events if 'fields'in v and v['repeat'] is False]
        assert [s['answer'] for s in rows[320:]]==data['methods'][arm]['answers']
        with localcontext() as ctx:
            ctx.prec=50
            for i,(s,x) in enumerate(zip(rows,raw,strict=True)):
                assert i==s['i']==x['i'] and s['job']==x['job']
                p=Decimal(1)
                for a in x['fields']:
                    lo,hi=sorted(Decimal(y) for y in a['scores'])
                    p*=hi.exp()/(lo.exp()+hi.exp())
                assert abs(float(p)-s['confidence'])<1e-14
                prev=[q for q in range(min(320,i)) if rows[q]['job']==s['job']]
                ceiling=max([0]+[rows[q]['confidence'] for q in prev if rows[q]['answer']!=expected[q]])
                assert s['prior']==ceiling and s['seen']==len(prev)
                assert (p>=Decimal('0.90'))==s['fixed']
                assert bool(prev and p>Decimal(ceiling))==s['local']
        result[arm]={}
        for phase,ids in [('teaching',range(320)),('later',range(320,480))]:
            for rule in ['local','fixed']:
                r=recount(ids,expected,rows,rule)
                result[arm].setdefault(phase,{})[rule]=r
                print(arm,phase,rule,*[r[k]for k in ('original_correct','admitted','wrong_admitted','review','errors_marked')],len(r['affected']))
            best=sorted(ids,key=lambda i:(-rows[i]['confidence'],i))[:len(ids)//2]
            result[arm][phase]['ranked_half_wrong']=sum(rows[i]['answer']!=expected[i] for i in best)
    return result


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    key,out=map(Path,sys.argv[1:])
    summary=score(ROOT,[key.read_bytes(),(ROOT/'options/predictions.json').read_bytes()])
    with out.open('x') as f:json.dump(summary,f,sort_keys=True,separators=(',',':'),allow_nan=False)
