"""Paired replay of five owner feedback histories, using the independent development key."""
from collections import Counter
import argparse,json,sys
from pathlib import Path
from zipfile import ZipFile
from prepare import ids,read,save,unique,digest,FAMILIES
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'labels'))
from score import score,read_pairs
METHODS=['alone','together','set','plain','retrieve']
CHOICES=('00','10','01','11')


def recording(file,name,tiny=False):
    with ZipFile(file)as z:
        data=z.read('events.jsonl')
        assert digest(data)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        assert z.read('health').strip()==b'ok' and z.read('status').strip()==b'0'
        report=json.loads(z.read('audit.json'),object_pairs_hook=unique)
    assert report['mode']==name and report['toy']==tiny
    events=[json.loads(s,object_pairs_hook=unique)for s in data.splitlines()]
    streams=[q for q in events if q['event']=='advice' and q['kind']=='stream']
    assert len(streams)==(6 if tiny else 480)==report['decisions']
    assert all(q['i']==i and q['mode']==name and q['prediction'] in CHOICES for i,q in enumerate(streams))
    if not tiny:assert [q['id']for q in streams]==ids()
    boundary=[q for q in events if q['event']=='exported']
    assert len(boundary)==1
    start,stop=events[0]['at'],events[-1]['at']
    replies=streams[-1]['at']-boundary[0]['at']
    main=streams[-1]['at']-start
    assert main>replies>0
    extra=stop-streams[-1]['at']
    assert extra>0
    confirmation=report['confirmation_by_job']
    metrics=dict(worker_ms=report['total_ms'],setup_and_early_ms=main-replies,later_ms=replies,
                 through_last_request_ms=main,checks_and_removal_ms=extra,
                 longest_confirmation_sum=max(confirmation.values()),within_budget=max(confirmation.values())<=60000,
                 host_after_feedback=report['history_bytes'],peak_history=report['storage']['bufferBytes'],
                 gpu_peak=report['gpu_peak'],process=report['rss'],approved_bytes=report['lesson_bytes'],
                 late=report['time_later'],transfer=report['time_transfer'],adapt=report['time_adapt'],
                 service_ns=report['service_ns'],tokens=report['tokens'],surviving=report['removals'],
                 process_interval_ms=stop-start)
    return streams,report,metrics


def compare(root,prefix,tiny=False):
    data={}
    scores={}
    base=None
    for name in METHODS:
        rows,report,metrics=recording(root/(prefix+name+'.zip'),name,tiny)
        if name=='alone':base=report
        assert base['definitions']==report['definitions'] and base['root']==report['root'] and base['recall']==report['recall']
        if name!='plain':
            assert base['approval']==report['approval'] and base['survivor']==report['survivor']
        else:
            assert not report['approval'] and not report['survivor']
        data[name]={q['id']:q['prediction']for q in rows}
        scores[name]=metrics
    assert len({tuple(x)for x in data.values()})==1
    return data,scores


def results(target,answers,reference='alone'):
    assert len(target)>0
    assert all(set(target)<=set(v) for v in answers.values())
    def calc(name):
        raw=answers[name]
        obs={k:raw[k] for k in target}
        assert set(obs.values())<=set(CHOICES)
        counted=score(target,obs)
        result=counted['overall']
        result['jobs']=counted['by_job']
        ref=answers[reference]
        change={}
        for label in ('agree','differ','all'):
            group=[k for k,v in target.items() if label=='all' or (v[0]==v[1])==(label=='agree')]
            y=[int(obs[k]==target[k])-int(ref[k]==target[k]) for k in group]
            u={j:sum(a for k,a in zip(group,y) if k[:3]==j) for j in FAMILIES}
            assigned={k[:3]for k in group}
            switch=[sum(ref[k][i]!=obs[k][i] for k in group) for i in [0,1]]
            gained=sum(a>0 for a in y)
            lost=sum(a<0 for a in y)
            assert gained-lost==sum(u.values())
            better=sum(a>0 for a in u.values())
            worse=sum(a<0 for a in u.values())
            change[label]=dict(total=len(group),fixed=gained,lost=lost,
                pairs_changed=sum(obs[k]!=ref[k] for k in group),by_project_changed=switch,
                families=len(assigned),better=better,worse=worse,tied=len(assigned)-better-worse,per_job_delta=u,
                answers_tied_across_projects=sum(obs[k][0]==obs[k][1] for k in group))
        result['change']=change
        return result
    return {k:calc(k)for k in answers}


def grade(rows,early,later):
    seq=ids()
    assert len(early)==320 and sorted(early)==sorted(seq[:320]) and sorted(later)==sorted(seq[320:])
    by={}
    for phase,label in [('early',early),('later',later),('all',early|later)]:
        by[phase]=results(label,rows)
    a=by['later']['alone']
    for name,v in by['later'].items():
        assert v['change']['all']['fixed']-v['change']['all']['lost']==v['exact']-a['exact']
    return by


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--feedback',type=Path)
    p.add_argument('--later',type=Path)
    p.add_argument('--toy',action='store_true')
    a=p.parse_args()
    rows,cost=compare(a.directory,'practice-' if a.toy else 'main-',a.toy)
    d=dict(cost=cost)
    if not a.toy:
        # The later key lives outside each model worker.
        assert digest(a.feedback.read_bytes())=='5d1a27441d3cf27505e9c688198b4b9bd86abdb4ce386eb82ba7ca5017b2b855'
        assert digest(a.later.read_bytes())=='595d49ee046b3f06b35a0ea2f703db6ccca1c05d17eabb90414f506367b9a30e'
        early={x['id']:x['after']for x in read(a.feedback)['items']}
        scores=d['scores']=grade(rows,early,read_pairs(a.later))
        solo=scores['later']['alone']
        for method in ['together','set']:
            item=scores['later'][method]
            m,b=cost[method],cost['alone']
            allowed=all(c['within_budget']for c in (m,b))
            quality=item['exact']>=solo['exact'] and item['differ']['exact']>=solo['differ']['exact']
            cheaper=m['worker_ms']<b['worker_ms'] or m['host_after_feedback']<b['host_after_feedback']
            d[method]=dict(allowed=allowed,quality=quality,cheaper=cheaper,carry=allowed and quality and cheaper)
    print(save(a.output,d))
