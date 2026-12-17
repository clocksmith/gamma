"""Recount private draft decisions, actual peer costs and separately timed host replay."""
from hashlib import sha256
from math import ceil
import json
from pathlib import Path
from statistics import median
import sys

from compare import grade, inputs, read, plain
from replay import ROOT, NAMES, check
from adjudicate import CHECKS
from names import distinct


def stats(rows):
    v=sorted(rows)
    return dict(n=len(v),median=round(median(v),6),p95=round(v[ceil(.95*len(v))-1],6),
                total=round(sum(v),6))


def run(folder,pack,mode):
    calls,memos,samples,events=check(folder,pack,mode)
    rows=[e for e in events if e['event']=='review' and not e['repeat']]
    assert len(rows)==len(calls)
    def summary(ys):
        timing={k:stats(x[k] for x in ys) for k in ('settled','load','first','wall','read','copy','record','retrieve','n','upload')}
        timing['concurrent']=sum(x['before']!=x['after'] for x in ys)
        if ys[0]['h'] is not None:
            timing['private_read_ms']=stats(x['load']+x['read']+x['copy']+x['retrieve'] for x in ys)
        return timing
    reset=next(e for e in events if e['event']=='restored')
    receipt=dict(process_ms=events[-1]['elapsed'],peak_device=max(e.get('peak',0) for e in events),
            pipeline_ms=next(e for e in events if e['event']=='pipeline')['elapsed'],
            lookup_ms=next(e for e in events if e['event']=='index')['ms'],
            reset_ms=reset['restoreAndVerify']+reset['probes'],
            high_rss=max(e.get('rss',0) for e in events),snapshots=sum(m['bytes'] for m in memos.values()),
            setup={k:dict(n=v['n'],bytes=v['bytes'],ms=v['restore']+v['prefill']+v['snapshot']) for k,v in memos.items()},
            prefixes={k:v['signature'] for k,v in memos.items()},file_sha256=sha256((folder/'samples.f32').read_bytes()).hexdigest(),
            ordered_sha256=sha256(samples).hexdigest(),
            initial=[f['chosen'] for f in next(e for e in events if e['event']=='recall')['report']],
            reset=reset,
            methods={arm:summary([x for (i,a),x in calls.items() if a==arm]) for arm in sorted({a for i,a in calls})})
    return calls,receipt


def amortization(dev,train,fits,trace):
    # Hypothetical repeat use on one warm session. Preloading and verifying the
    # chat are shared. Keep the real support run including its cold startup.
    mode=trace['delays']['difference']
    upfront=(train['process_ms']+1000*sum(fits[w] for w in ('review_s','fit_s','write_s'))+mode['files'])
    observed=dev['methods']['suffix']['private_read_ms']
    host=sum(v+sum(w) for v,w in zip(trace['normalize'],mode['wall'],strict=True))
    read_per=(observed['total']+host)/observed['n']
    comparisons={}
    for name,x in dev['methods'].items():
        start=0 if name=='suffix' else dev['setup']['plain' if name=='retrieve' else name]['ms']
        if name=='retrieve':start+=dev['lookup_ms']
        per=x['settled']['total']/x['settled']['n']
        def count(g):
            gap=g*per-read_per
            return max(1,ceil((upfront-g*start)/gap)) if gap>0 else None
        comparisons[name]=dict(prep_ms=start,per_ms=per,parity_uses=count(1),five_percent_uses=count(.95))
    return dict(fit_and_collect_ms=upfront,read_plus_host_ms=read_per,warm_repeats=comparisons)


def score(folder):
    for s in (ROOT/'FREEZE.sha256').read_text().splitlines()+(ROOT/'NAMES.sha256').read_text().splitlines():
        h,name=s.split()
        assert sha256((ROOT/name).read_bytes()).hexdigest()==h,name
    pack=ROOT/'receipts/inputs.json'
    controls=folder/'controls.json'
    cpu=json.loads((folder/'first.json').read_bytes())
    assert cpu['predictions']==plain(pack)['predictions']
    test,dev=run(folder/'preview',pack,'review')
    cases=inputs()
    ids=[x['id'] for x in cases]
    frozen=json.loads(controls.read_bytes())
    assert frozen=={**cpu['predictions'],**{a:{name:test[i,a]['answers'] for i,name in enumerate(ids)} for a in NAMES}}
    ordinary=grade(controls)
    first=max(x['case_exact'] for x in ordinary.values())
    result={'application_ms':stats(cpu['code_ms']),'review':dev,'quality':ordinary,
            'fit_allowed':first<58,'controls_sha256':sha256(controls.read_bytes()).hexdigest()}
    if first>=58 or not (folder/'files/all.json').exists():return result
    files=folder/'files'
    _,train=run(folder/'support',folder/'train.json','support')
    trace=json.loads((files/'trace.json').read_bytes())
    fits=json.loads((files/'fit.json').read_bytes())
    assert train['ordered_sha256']==fits['sha256']
    all_pred=json.loads((files/'all.json').read_bytes())
    frozen=distinct(frozen)
    assert all(all_pred[a]==p for a,p in frozen.items())
    assert len(trace['changes'])==len(cases)
    for mode,skills in fits['files'].items():
        for j,key in enumerate(CHECKS):
            b=(files/mode/(key+'.rvp')).read_bytes()
            assert 0<len(b)==skills[key]['bytes']<=16384
            assert sha256(b).hexdigest()==skills[key]['sha256']
            assert all(int(all_pred[mode][k][j])==(trace['scores'][mode][i][j]>=0) for i,k in enumerate(ids))
    q=grade(files/'all.json')
    assert set(q)==set(fits['files'])|set(frozen)|{'mixed'}
    for k in ids:
        assert all_pred['mixed'][k]==''.join(all_pred[a][k][j] for j,a in enumerate(fits['mixed']))
    truth=read('judge.json')
    hit={a:{k for k,v in rows.items() if v==truth[k]} for a,rows in all_pred.items()}
    for a,v in q.items():
        assert v['case_exact']==len(hit[a])
        v['candidate_gains']=sorted(hit['difference']-hit[a])
        v['candidate_losses']=sorted(hit[a]-hit['difference'])
        v['false_support']=sum(truth[k][0]=='0' and all_pred[a][k][0]=='1' for k in ids)
        v['missed_disclosure']=sum(truth[k][2]=='1' and all_pred[a][k][2]=='0' for k in ids)
    best=max(len(x) for a,x in hit.items() if a!='difference')
    leaders=sorted(a for a in q if a!='difference' and len(hit[a])==best)
    win=len(hit['difference'])-best
    protected=all(q['difference']['per_check_correct'][j]>=q[a]['per_check_correct'][j]
                  for j in ('supported','disclosed') for a in leaders)
    result.update(quality=q,training=train,ordinary_leaders=leaders,primary_gain=win,protected=protected,
                  estimate_only=amortization(dev,train,fits,trace),
                  next_trial=win>=7 and protected,host_ms=dict(normalize=stats(trace['normalize']),
                    cycle=stats(trace['changes']),modes={m:dict(size=v['bytes'],load=v['files'],
                    attach=stats(x[0] for x in v['wall']),read=stats(x[1] for x in v['wall']),
                    remove=stats(x[2] for x in v['wall'])) for m,v in trace['delays'].items()}))
    return result


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    directory=Path(sys.argv[1])
    result=score(directory)
    text=json.dumps(result,indent=2,sort_keys=True)+'\n'
    target=directory/('scores.json' if 'training' in result else 'ordinary.json')
    if sys.argv[2:]==['write']:target.write_text(text)
    else:assert target.read_text()==text
    for n,v in result['quality'].items():
        print(f"{n:12s}",v['case_exact'],v['group_exact'],*[v['per_check_correct'][j] for j in CHECKS])
    print({k:result[k] for k in ('fit_allowed','ordinary_leaders','primary_gain','protected','next_trial') if k in result})
