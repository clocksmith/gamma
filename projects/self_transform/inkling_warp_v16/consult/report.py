"""A causal allocation replay plus separate hindsight bounds. No claim of mixed hardware timing."""
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
from statistics import median
from argparse import ArgumentParser
import json
import math
import sys

from assign import ROOT, TASKS, METHODS, learn, order, digest, packed
from score import score, read
from paired import compare
from metrics import summary


def observe(folder,name):
    with ZipFile(folder/(name+'.zip')) as z:
        events=list(map(json.loads,z.read('stream/events.jsonl').splitlines()))
        trace=json.loads(z.read('stream/metrics.json'))
        answers=json.loads(z.read('stream/predictions.json'))['base']
    def all_of(k):
        return [e for e in events if e['event']==k]
    wall=all_of('settled')
    feedback=all_of('feedback')
    model=all_of('predicted')
    saved={}
    costs={}
    for i,(v,f,a) in enumerate(zip(model,feedback,wall,strict=True)):
        if i>=480:
            assert v['repeat'];continue
        item=ORDERED[i][2]
        assert not v['repeat'] and v['i']==f['i']==a['context']['i']==i
        if f['stored'] is not None:
            assert name=='cache' and i<320
            saved[v['job']]=f['stored']['bytes']
        costs[item]=a['wall']+f['elapsed']
    final=trace['time']['final']['total_ms']['total']
    assert abs(sum(costs[x] for _,_,x in ORDERED[320:])-final)<.001
    assert trace['stream']['shared_bytes']+sum(saved.values())==feedback[479]['host']
    return dict(answers=answers,wall=costs,files=saved,shared=trace['stream']['shared_bytes'],
        retained=feedback[479]['host'],total_ms=trace['stream']['elapsed'],
        observed_final_ms=final,rest_ms=trace['stream']['elapsed']-final,
        peak_bytes=trace['stream']['max_snapshot_bytes'])


ORDERED=list(order())


def deploy(paths,labels,arms,actual):
    # The two readings always have their own original first answer in the prompt.
    calls=Counter();decisions={};costs=[]
    for r,j,key in ORDERED:
        if r<16:
            decisions[key]='00'  # Unscored padding for the original scorer.
            continue
        methods=paths[j]
        out=''.join(arms[m]['answers'][key][f] for f,m in enumerate(methods))
        decisions[key]=out
        read=[m for m in METHODS if m in methods]
        calls.update(read)
        costs.append(sum(arms[m]['wall'][key] for m in read))
    grade=score(actual,{'rule':decisions})['arms']['rule']
    cached=[j for j in TASKS if 'cache' in paths[j]]
    charged=sum(v['rest_ms'] for v in arms.values())+sum(costs)
    warm=arms['cache']['shared']+sum(arms['cache']['files'][j] for j in cached)
    return dict(answers={k:decisions[k] for k in actual},quality=grade,visits=calls,cache_jobs=cached,
        charged_ms=charged,requests_ms=summary(costs),retained_snapshot_bytes=warm,
        against={k:compare(q,decisions,actual) for k,q in labels.items()})


def ceiling(arms,actual,pool):
    choices={k:arms[k] for k in pool}
    group={}
    whole=parts=0
    for _,j,k in ORDERED[320:]:
        hits={name:v[k]==actual[k] for name,v in choices.items()}
        whole+=int(any(hits.values()))
        parts+=int(all(any(v[k][f]==actual[k][f] for v in choices.values()) for f in (0,1)))
        c=group.setdefault(j,Counter())
        c.update(hits)
    by_job=sum(max(v.values()) for v in group.values())
    assert by_job<=whole<=parts<=160
    return dict(one_path_per_job=by_job,one_per_request=whole,one_per_question=parts)


def replay(folder,plan,truth,code):
    assert digest(truth.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    assert packed(learn(folder))==plan.read_bytes()
    controls=read(plan)
    actual=read(truth)
    arms={name:observe(folder,name) for name in METHODS}
    assert all(arms[k]['shared']==arms['plain']['shared'] for k in METHODS)
    outcomes={k:v['answers'] for k,v in arms.items()}
    outcomes['code']=read(code)['rule']
    full=score(actual,outcomes)['arms']
    def fixed(m):return {j:[m,m] for j in TASKS}
    oracle=ceiling(outcomes,actual,METHODS)
    ordinary=ceiling(outcomes,actual,(*METHODS,'code'))
    paths={'fixed':fixed(controls['global_choice'])}
    opts=controls['choices']
    for n in ('0','5','20'):
        for k in ('pair','both'):
            paths[k+n]={j:[opts[k+n][j]]*2 for j in TASKS}
    paths['split']={j:[opts['first20'][j],opts['second20'][j]] for j in TASKS}
    proposals={k:deploy(v,outcomes,arms,actual) for k,v in paths.items()}
    resources={name:{k:v for k,v in arm.items() if k not in ('answers','wall')} for name,arm in arms.items()}
    return dict(manifest=digest(plan.read_bytes()),paths=paths,proposals=proposals,observed=resources,
        controls=full,oracle=oracle,with_code=ordinary)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p=ArgumentParser()
    for path in ('folder','plan','truth','code','output'):p.add_argument(path,type=Path)
    a=p.parse_args()
    d=replay(a.folder,a.plan,a.truth,a.code)
    print({k:v['joint'] for k,v in d['controls'].items()},d['oracle'],d['with_code'])
    for name,v in d['proposals'].items():
        print(name,v['quality']['joint'],dict(v['visits']),round(v['requests_ms']['total']/1000,2),
              round(v['charged_ms']/1000,2),v['retained_snapshot_bytes'])
    with a.output.open('xb') as f:f.write(packed(d))
