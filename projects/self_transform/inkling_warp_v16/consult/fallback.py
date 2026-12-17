"""Post hoc code and confidence diagnostic on the original cache answers."""
from pathlib import Path
import json
import math
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chronology import digest,order,packed,TASKS
from paired import compare
from score import read,score

CUTS=(0,.25,.5,1,1.5,2,3,4,5,20)
SEEN='e525be76883975a65519dc39160c04481a9f0e370e8fe89f8a9db1143bd30e95'


def route(fields,code,cut):
    assert len(code)==2 and len(fields)==2
    sources=[]
    result=''
    for f,b in zip(fields,code,strict=True):
        no,yes=f['scores']
        assert math.isfinite(no) and math.isfinite(yes)
        assert f['chosen']==str(int(yes>no))
        use_code=abs(yes-no)<cut
        result+=b if use_code else f['chosen']
        sources.append(use_code)
    return result,sources


def test(root,key):
    truth=read(key)
    assert digest(key.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    rules=read(root/'ordinary/predictions.json')['rule']
    path=root/'queues/cache.zip'
    assert digest(path.read_bytes())==SEEN
    with ZipFile(path) as z:
        cache=json.loads(z.read('stream/predictions.json'))['base']
        raw=[x for x in map(json.loads,z.read('stream/events.jsonl').splitlines()) if x['event']=='predicted' and not x['repeat']]
    assert len(raw)==480
    by_item={}
    for i,(_,job,uid) in enumerate(order()):
        x=raw[i]
        assert i==x['i'] and job==x['job']
        by_item[uid]=x['fields']
    def run(cut):
        return {k:route(fields,rules[k],cut) for k,fields in by_item.items()}
    all_runs={c:run(c) for c in CUTS}
    votes={c:{k:v[0] for k,v in sorted(rr.items())} for c,rr in all_runs.items()}
    assert votes[0]==cache
    grades={c:score(truth,{'mixed':data})['arms']['mixed'] for c,data in votes.items()}
    control=score(truth,{'rule':rules,'cache':cache})['arms']
    def summarize(y):
        return {f:y[f] for f in ['joint','first','second','jobs']}
    sweep=[]
    for t in CUTS:
        ref=all_runs[t]
        sweep.append({'cut':t,'result':summarize(grades[t]),
            'code_votes':sum(sum(ref[k][1]) for k in truth),
            'both_code':sum(all(ref[k][1]) for k in truth),
            'sha256':digest(packed({k:votes[t][k] for k in truth}))})
    # A stability check, not unseen evidence. Each threshold for j excludes j's score.
    selected={j:max(CUTS,key=lambda t:grades[t]['joint']-grades[t]['jobs'][j]['joint']) for j in TASKS}
    folded={k:votes[selected[j]][k] for _,j,k in order()}
    best=max(CUTS,key=lambda t:grades[t]['joint'])
    chosen=votes[best]
    partitions={}
    for t,job,k in order():
        if t<16:continue
        for f in range(2):
            label='defer' if all_runs[best][k][1][f] else 'keep'
            section=partitions.setdefault(label,dict(code=0,cache=0,n=0))
            section['n']+=1
            section['code']+=int(rules[k][f]==truth[k][f])
            section['cache']+=int(cache[k][f]==truth[k][f])
    return dict(method='exploratory only',sweep=sweep,
        controls={s:summarize(u) for s,u in control.items()},first_best=best,parts=partitions,
        from_cache=compare(cache,chosen,truth),from_rule=compare(rules,chosen,truth),
        leave_one_job_out={'cuts':selected,'result':summarize(score(truth,{'fold':folded})['arms']['fold'])},
        later_guesses={k:chosen[k] for k in truth})


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    result=test(Path(sys.argv[1]),Path(sys.argv[2]))
    print([(s['cut'],s['result']['joint'],s['code_votes']) for s in result['sweep']])
    print(result['parts'],result['leave_one_job_out']['result']['joint'])
    print({k:t for k,t in result['from_cache'].items() if isinstance(t,int)})
    if len(sys.argv)>3:
        with Path(sys.argv[3]).open('xb') as t:t.write(packed(result))
