"""Replay costs, optimizer traces and frozen artifacts; the independent scorer judges answers."""
from pathlib import Path
import json,hashlib,math,struct
from collections import Counter
import score

here=Path(__file__).resolve().parent
source=here.parents[1]/'inkling_warp_v10'
def lines(filename):
    return [score.decode(s) for s in Path(filename+'.jsonl').read_text().splitlines()]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def near(a,b):
    assert math.isclose(a,b,rel_tol=1e-5,abs_tol=1e-6),(a,b)
def recount():
    trials=score.decode(Path('verdict.json').read_text())
    assert trials['blind_locked'] and not trials['v11_qualified']
    trace=lines('trace')
    assert trace[0]['event']=='loaded' and trace[0]['threads']==6 and trace[-1]['event']=='done'
    assert all(x['rss_kib']>0 for x in trace)
    at=iter(trace[1:])
    def event(label,**keys):
        e=next(at)
        assert e['event']==label and all(e[k]==v for k,v in keys.items()),(e['event'],label,keys)
        if 'seconds' in e:assert math.isfinite(e['seconds']) and e['seconds']>0
        return e
    train=score.decode((source/'train.json').read_text())
    archive=score.decode((here.parent/'archive/summary.json').read_text())
    stored=score.decode(Path('params/sha.json').read_text())
    fits={(r['id'],r['arm'],r['step']):r['margin'] for r in lines('fits')}
    arms=('continued','schedule','svd','both')
    steps=Counter()
    valtime=Counter()
    calctime=Counter()
    costs={}
    expected=258048
    for idx,(task,rows) in enumerate(train.items()):
        g=event('gradient',task=task)
        assert min(g['norms'])>0 and g['nodes']<g['tokens']
        prep=g['seconds']
        for i in (11,17,23):
            site=event('site',task=task,layer=i)
            assert 0<site['energy']<=1.001 and site['slope']<0 and abs(site['relative']-.01)<1e-5
            prep+=site['seconds']
        starts={}
        for arm in arms[idx:]+arms[:idx]:
            armref=trials['arms'][arm]
            def result(s):return armref['fit'][str(s)][task]
            warm=arm in ('svd','both')
            sched=arm in ('schedule','both')
            init=event('init',task=task,arm=arm)['sha']
            assert init==starts.setdefault(warm,init)
            if not warm:near(g['loss'],result(0)['bce'])
            durations=[]
            for step in range(25):
                if step==2:
                    checkpoint=event('step3',task=task,arm=arm)
                    if arm=='continued':
                        assert checkpoint['sha']==sha(source/(task+'.f32'))
                        near(result(3)['bce'],archive[task]['after_step3'])
                u=event('update',task=task,arm=arm,step=step)
                lr=.005*(1+math.cos(math.pi*step/25))/2 if sched else .0005
                near(u['lr'],lr)
                assert len(u['margins'])==8 and all(math.isfinite(x) for x in u['margins'])
                for a,b in u['grads'].values():
                    assert a>=0 and b>=0 and math.isfinite(a+b)
                    if step==0 and not warm:assert a==0 and b>0
                losses=[]
                for row,v in zip(rows,u['margins'],strict=True):
                    x=-v if row['gold']=='YES' else v
                    losses.append(max(0,x)+math.log1p(math.exp(-abs(x))))
                    if step in (0,3):assert fits[row['id'],arm,step]==v
                near(math.fsum(losses)/8,u['loss'])
                assert u['optimizer_bytes']==2*expected+24
                durations.append(u['seconds'])
                steps[arm]+=1
            f=event('fitted',task=task,arm=arm)
            near(f['loss'],result(25)['bce'])
            assert f['correct']==result(25)['correct'] and f['ordered']==result(25)['ordered']
            assert f['complete']==result(25)['complete_pairs']
            path=Path(f'params/{task}-{arm}.f32')
            assert f['bytes']==path.stat().st_size==expected
            assert sha(path)==stored[task][arm]==f['sha']
            assert all(math.isfinite(v) for (v,) in struct.iter_unpack('<f',path.read_bytes()))
            assert sum(durations)+f['final_seconds']<=f['seconds']
            calctime[arm]+=f['seconds']+(prep if warm else 0)
            costs[task,arm]=dict(
                gradient_and_svd_s=prep if warm else 0.,train_and_rescore_s=f['seconds'],
                adam_tensor_bytes=u['optimizer_bytes'],active_bytes=expected,
                median_update_s=sorted(durations)[12],longest_update_s=max(durations))
        assert len(set(starts.values()))==2
    assert all(steps[arm]==75 for arm in arms)
    sealed=event('sealed')
    assert sealed['manifest']==sha(Path('params/sha.json'))
    for task in (*train,'intake+appeal'):
        for arm in arms:
            r=event('validation',task=task,arm=arm)
            valtime[arm]+=r['seconds']
    done=event('done')
    assert next(at,None) is None and done['seconds']>sealed['seconds']
    return dict(peak_reported_kib=max(e['rss_kib'] for e in trace),wall_s=done['seconds'],
                sealed_s=sealed['seconds'],accounted_fit_s=calctime,validation_s=valtime,
                costs={t:{a:costs[t,a] for a in arms} for t in train})
if __name__=='__main__':print(json.dumps(recount(),indent=2,sort_keys=True))
