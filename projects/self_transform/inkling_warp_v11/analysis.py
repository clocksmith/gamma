"""Cross-check enrollment and report exploratory movement at the pair level."""
from pathlib import Path
from collections import Counter
import json,math
import score

def read(path):
    return json.loads(Path(path+'.json').read_text())
def lines(path):
    return list(score.read_lines(Path(path+'.jsonl')))

def verify():
    extra=('ridge','contrast') + (('role_ridge','role_contrast') if Path('role.jsonl').is_file() else ())
    data=read('data')
    report=read('verdict')
    groups,expected=score.index_data(data)
    margins=score.index_margins(lines('margins'),expected)
    assert len(margins)==704 and report['blind_locked']
    lex=lines('text') + (lines('role') if 'role_ridge' in extra else [])
    txt={(r['id'],arm) for r in data if r['split']=='val' for arm in extra}
    lexical={(r["id"],r["arm"]):r["margin"] for r in lex}
    assert set(lexical)==txt and len(lex)==len(txt) and all(map(math.isfinite,lexical.values()))
    margins.update(lexical)
    layout=read('layout')
    trace=lines('trace')
    assert trace[0]['event']=='loaded' and trace[0]['threads']==6
    pins=[r['sha'] for r in trace if r['event'] in ('fp16','q16')]
    previous=[r['sha'] for r in lines(str(Path(__file__).resolve().parents[1]/'inkling_warp_v10/cp01/trace')) if r['event'] in ('fp16','lattice')]
    assert pins==previous and len(pins)==4
    events=iter(r for r in trace if r['event']=='scored')
    ledger={}
    for arm,split,k in [('fp16','val',0),('q16','fit',0),('q16','val',0),('icl4','val',4),('icl8','val',8)]:
        subtotal=Counter()
        for task in score.TASKS:
            spec=layout[f'{task}-{split}-{k}']
            ix=spec['demos']
            assert len(set(ix))==len(ix)==k
            labels=Counter(r['gold'] for r in data if r['id'] in ix and r['task']==task and r['split']=='fit')
            assert labels['YES']==labels['NO']==k//2
            for j,batch in enumerate(spec['batches']):
                r=next(events)
                assert (r['arm'],r['split'],r['task'],r['batch'])==(arm,split,task,j)
                assert 0<r['seconds'] and batch['longest']<=512 and r['nodes']<=820
                for key in ('nodes','tokens','n'):assert r[key]==batch[key]
                subtotal.update({key:r[key] for key in ('seconds','n','nodes','tokens')})
        ledger[f'{arm}_{split}']=dict(subtotal)
    assert next(events,None) is None and sum(v['n'] for v in ledger.values())==704
    stats={}
    for task in score.TASKS:
        key=groups[task,'val']
        result=report['tasks'][task]
        prior=result['q16_intercept']
        fit=[margins[id,'q16'] for d in groups[task,'fit'].values() for id in d.values()]
        assert abs(sum(1/(1+math.exp(-m-prior)) for m in fit)-24)<1.e-8
        def decide(name):
            arm,offset=('q16',prior) if name=='q16_intercept' else (name,0)
            pairs=[(margins[d['YES'],arm],margins[d['NO'],arm]) for d in key.values()]
            obs=score.metrics(pairs,offset)
            if name in result['arms']:assert obs==result['arms'][name]
            p=[int(x>y)-int(x<y) for x,y in pairs]
            for increasing in (True,False):
                vals=sorted(set(v for pair in pairs for v in pair))
                cuts=[-math.inf]+[(x+y)*.5 for x,y in zip(vals,vals[1:])]+[math.inf]
                best=max(sum((x>t>y if increasing else x<t<y) for x,y in pairs) for t in cuts)
                assert best==obs['increasing_ceiling' if increasing else 'decreasing_ceiling']
            return obs,p,{id for d in key.values() for label,id in d.items() if (margins[id,arm]>-offset)==(label=='YES')}
        base,ordering,correct=decide('q16')
        arms={}
        for name in [*score.ARMS,'q16_intercept',*extra]:
            obs,p,wins=decide(name)
            assert len(wins)==obs['correct']
            if name=='q16_intercept':assert p==ordering
            arms[name]=dict(**obs,order_repaired=sum(x<1 and y==1 for x,y in zip(ordering,p)),
                             order_broken=sum(x==1 and y<1 for x,y in zip(ordering,p)),
                             fixed=sorted(wins-correct),lost=sorted(correct-wins))
        stats[task]=arms
    return dict(ledger=ledger,max_reported_kib=max(e['rss_kib'] for e in trace),tasks=stats)
if __name__=='__main__':print(json.dumps(verify(),indent=2))
