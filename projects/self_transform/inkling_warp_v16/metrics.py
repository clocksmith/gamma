"""Describe every request and every role. No threshold or model selection."""
from pathlib import Path
from statistics import median
import math
import sys

from chronology import digest, packed, order
from score import read, score
from verify import verify


def summary(values):
    xs=sorted(values)
    return dict(n=len(xs),total=round(sum(xs),6),median=round(median(xs),6),
                p95=round(xs[math.ceil(len(xs)*.95)-1],6),max=round(xs[-1],6))


def accuracy(y,actual,base,indices):
    ok=[int(y[i]==actual[i]) for i in indices]
    prior=[int(base[i]==actual[i]) for i in indices]
    return dict(n=len(ok),joint=sum(ok),
                first=sum(y[i][0]==actual[i][0] for i in indices),
                second=sum(y[i][1]==actual[i][1] for i in indices),
                gains=sum(x>a for x,a in zip(ok,prior,strict=True)),
                losses=sum(x<a for x,a in zip(ok,prior,strict=True)),
                changes=sum(y[i]!=base[i] for i in indices))


def main(path,source,key,destination,capture=True):
    report,rows=verify(path,source,capture=capture)
    assert report['mode']!='smoke'
    truth=read(key)
    assert digest(key.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    ids=order()
    cases=read(source)
    expected=cases['feedback']+[truth[k] for _,_,k in ids[320:]]
    pred=read(path/'predictions.json')
    assert score(truth,pred)==read(path/'grade.json')
    arrays={k:[v[item] for t,j,item in ids] for k,v in pred.items()}
    for i,(e,s,l) in enumerate(rows):
        assert e['job']==ids[i][1]
        assert arrays['base'][i]==''.join(q['chosen'] for q in e['fields'])
        assert i>=320 or (l['label']==expected[i] and l['changed']==(arrays['base'][i]!=expected[i]))
        for k,z in e['proposed'].items():assert z['prediction']==arrays[k][i]
    groups={'first':range(20),'initial':range(80),'middle':range(80,200),
            'late':range(200,320),'feedback':range(320),'final':range(320,480)}
    first=arrays['base']
    arms={k:{name:accuracy(u,expected,first,a) for name,a in groups.items()} for k,u in arrays.items()}
    resources={}
    for name,ind in groups.items():
        resources[name]=dict(answers_ms=summary([rows[i][1]['wall'] for i in ind]),
           restore_ms=summary([rows[i][0]['load'] for i in ind]),
           states_ms=summary([sum(q['copy'] for q in rows[i][0]['spans']) for i in ind]),
           input=summary([rows[i][0]['n'] for i in ind]),
           total_ms=summary([rows[i][1]['wall']+rows[i][2]['elapsed'] for i in ind]),
           observed_host=summary([rows[i][2]['host'] for i in ind]))
    per_job={}
    for job in sorted(cases['jobs']):
        fit=[i for i,r in enumerate(ids) if r[1]==job and i<320]
        test=[i for i,r in enumerate(ids) if r[1]==job and i>=320]
        assert len(fit)==16 and len(test)==8
        details={}
        for name,p in arrays.items():
            d=accuracy(p,expected,first,test)
            if name in rows[0][0]['proposed']:
                d.update(fit_ms=sum(rows[i][2]['results'][name]['update'] for i in fit),
                         predict_ms=sum(rows[i][0]['proposed'][name]['ms'] for i in fit),
                         deploy_ms=sum(rows[i][0]['proposed'][name]['ms'] for i in test))
            details[name]=d
        per_job[job]=dict(labels_changed=sum(first[i]!=expected[i] for i in fit),
            fit_all_ms=sum(rows[i][1]['wall']+rows[i][2]['elapsed'] for i in fit),
            first_ms=rows[fit[0]][1]['wall'],first_final_ms=rows[test[0]][1]['wall'],quality=details)
    for name in rows[0][0]['proposed']:
        arms[name]['charged']=dict(
            bind_ms=summary([r['proposed'][name]['bind'] for r,_,_ in rows]),
            final_eval_ms=summary([r['proposed'][name]['inference'] for r,_,_ in rows[320:]]),
            update_ms=summary([z['results'][name]['update'] for _,_,z in rows[:320]]),
            max_collection_ms=max(v['quality'][name]['fit_ms']+v['quality'][name]['predict_ms'] for v in per_job.values()),
            independence_ms=sum(r['proposed'][name]['independent'] for r,_,_ in rows),
            emitted_bytes=report['catalog'][name]['bytes'])
    result={'mode':report['mode'],'phases':arms,'jobs':per_job,'time':resources,
            'first16_calls_per_job_ms':summary([r['fit_all_ms'] for r in per_job.values()]),
            'stream':report,'base_misses_during_feedback':320-arms['base']['feedback']['joint']}
    with destination.open('xb') as f:f.write(packed(result))
    print(report['mode'],report['elapsed'],result['first16_calls_per_job_ms'])
    print('phase joint pairs first four, next six, last six, final eight per job')
    for name,d in arms.items():
        print(name,*[d[k]['joint'] for k in ('initial','middle','late','final')],
              'gained / lost',d['final']['gains'],d['final']['losses'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    main(*map(Path,sys.argv[1:]))
