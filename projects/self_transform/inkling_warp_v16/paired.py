"""Describe the overlap of existing results. All upper bounds use hindsight and cannot be deployed."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import json
import sys

from chronology import order,digest
from score import score,read
from verify import FILES,MODES


def compare(a,b,key):
    # A is unchanged, B is the candidate. Job is the unit for paired counts.
    groups={}
    counts=Counter()
    for r,j,k in order():
        if r<16:continue
        y=key[k]
        p,q=a[k],b[k]
        good=int(p==y)
        new=int(q==y)
        groups.setdefault(j,[]).append(new-good)
        counts['same']+=int(p==q)
        counts['gained']+=int(new>good)
        counts['lost']+=int(good>new)
        counts['both_wrong']+=int(not good and not new)
        counts['both_right']+=int(good and new)
        counts['either']+=int(good or new)
        counts['complementary']+=int(not good and not new and all(t==u or t==v for t,u,v in zip(y,p,q,strict=True)))
        for f in range(2):
            counts[f'changed_q{f+1}']+=int(p[f]!=q[f])
            counts[f'fixed_q{f+1}']+=int(p[f]!=y[f] and q[f]==y[f])
    net={j:sum(groups[j]) for j in sorted(groups)}
    s=list(net.values())
    assert len(s)==20 and all(len(v)==8 for v in groups.values())
    assert sum(s)==counts['gained']-counts['lost']
    assert counts['either']+counts['both_wrong']==160
    return dict(**counts,job_net=net,up=sum(v>0 for v in s),down=sum(v<0 for v in s),
                tied=s.count(0),gain=sum(s),net_without_job={j:sum(s)-x for j,x in net.items()})


def read_arm(root,name):
    with ZipFile(root/(name+'.zip')) as z:
        d=json.loads(z.read('stream/predictions.json'))
        report=json.loads(z.read('stream/report.json'))
        metrics=json.loads(z.read('stream/metrics.json'))
        assert metrics['stream']==report and report['mode']==name
        queue=root/(name+'.json')
        assert digest(queue.read_bytes())==FILES[MODES.index(name)]
        return d,metrics,read(queue)['feedback']


def compare_arms(where,rule,labels,modes):
    truth=read(labels)
    assert digest(labels.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    arms={'code':read(rule)['rule']}
    costs={}
    feedback=None
    for mode in modes:
        arm,report,f=read_arm(where,mode)
        if feedback is None:feedback=f
        assert feedback==f
        arms[mode]=arm['base']
        for name in ('calibrate','small','medium','output','large'):
            arms[mode+'-'+name]=arm[name]
        costs[mode]=dict(wall_s=report['stream']['elapsed']/1000,roles_peak=report['stream']['max_snapshot_bytes'],
             all_ms=report['time']['final']['total_ms'],new_tokens=report['time']['final']['input']['total'],
             learning_ms=report['first16_calls_per_job_ms'])
    grade=score(truth,arms)['arms']
    summary={k:{s:g[s] for s in ('first','second','joint')} for k,g in grade.items()}
    overlap={a:{b:compare(arms[a],arms[b],truth) for b in arms if b!=a} for a in ('code',*modes)}
    for a,table in overlap.items():
        for b,delta in table.items():
            assert delta['job_net']=={k:v['joint']-grade[a]['jobs'][k]['joint'] for k,v in grade[b]['jobs'].items()}
    return dict(quality=summary,costs=costs,comparison=overlap)


def describe(d):
    for name,score in d['quality'].items():
        print(name,score['joint'],score['first'],score['second'])
    for a,table in d['comparison'].items():
        for b,v in table.items():
            if b in ('code','plain','cache','retrieve','plain-medium') and a!=b:
                print(a,'to',b,*(v[k] for k in ('gained','lost','up','tied','down','both_wrong','complementary')))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p,r,l,out,*modes=sys.argv[1:]
    assert modes and modes[0]=='plain' and set(modes)<=set(MODES[1:]) and len(set(modes))==len(modes)
    data=compare_arms(Path(p),Path(r),Path(l),modes)
    describe(data)
    with Path(out).open('x') as w:json.dump(data,w,indent=1,sort_keys=True)
