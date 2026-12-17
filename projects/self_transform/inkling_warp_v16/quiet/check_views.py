"""Reapply the complete interactive audit to another source manifest, then compare all operations."""
from pathlib import Path
from statistics import median
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'owner'))
import check as owner


def stable(x):
    return {k:v for k,v in x.items() if k not in ('wall','ms')}


def check(folder,receipt,mode,previous=None):
    assert mode in ('guard','quick')
    owner.HERE=HERE/mode
    report=owner.review(folder,receipt,previous)
    ref=HERE.parent/'owner'/('reloaded.json' if previous else 'confirmed.json')
    prior,now=[json.loads(p.read_bytes()) for p in [ref,receipt]]
    assert prior['source']!=now['source'] and prior['result']==now['result']
    assert list(map(stable,prior['timeline']))==list(map(stable,now['timeline']))
    rows=[e for e in owner.parse(folder/'events.jsonl') if e['event']=='handled']
    assert len(rows)==len(now['timeline'])
    kept=0
    outputs=[]
    lastwrites=0
    lastchecks=0
    for a,b,e in zip(prior['timeline'],now['timeline'],rows,strict=True):
        v=e['view']
        writes=v['writes']
        assert writes>=lastwrites and v['checked']>=lastchecks
        if v['restored']:
            assert writes>lastwrites and v['checked']>lastchecks
        else:
            if b['n']>1 and not b.get('kept'):
                assert writes==lastwrites,(b['n'],writes,lastwrites)
            kept+=1
        lastwrites=writes
        lastchecks=v['checked']
        if b['ok'] and b['op'] in ['status','save','undo','redo','forget','enable','cancel','close','open']:
            assert not v['restored']
        if b['ok'] and b['op'] in ['load','confirm','teach','ask'] and not b.get('kept'):
            assert v['restored']
        assert v['kept']==kept
        outputs.append([e['n'],a['op'],b['ok'],a['wall'],b['wall'],v['restored']])
    assert kept
    def group(x):
        old=[a[3] for a in x]
        new=[a[4] for a in x]
        return dict(n=len(x),old_total_ms=sum(old),new_total_ms=sum(new),
            old_median_ms=median(old),new_median_ms=median(new))
    report.update(kept=kept,commands_ms=group(outputs),
                  clean_ms=group([a for a in outputs if not a[5]]),
                  write_ms=group([a for a in outputs if a[5]]),
                  by_step=outputs,control=owner.digest(ref.read_bytes()))
    return report


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    mode=sys.argv[1]
    folder,receipt,result,*old=map(Path,sys.argv[2:])
    d=check(folder,receipt,mode,*old)
    with result.open('xb') as f:f.write(owner.packed(d))
    print(d['commands'],d['kept'],d['clean_ms'])
