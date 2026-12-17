"""Recreate the dispatch order, hash comparisons, paired times and exact decisions."""
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys
from build import DATA
from bundle import ROOT, TASKS, encoded, digest as sha

sys.path.insert(0,str(ROOT.parent/'preview'))
from replay import MODEL, GIB, BANK, key, order, choice, read_run, digest
from adjudicate import score

WORKER='18f0862e06ebf9af592af120bcc4f09d32b4d25a3a32779be4019d22412bed35'
ARMS=['serial','fork','flat']
DEVICE=7835222016


def load(p):return json.loads(p.read_bytes())


def summary(ms):
    v=sorted(ms)
    return dict(n=len(v),median=round(median(v),4),p95=round(v[ceil(.95*len(v))-1],4),
                total=round(sum(v),4))


def verify(run,worker=WORKER):
    desk=ROOT/'receipts/desk'
    p=desk/'inputs.json'
    assert sha(p.read_bytes())==DATA
    raw=load(p)
    for k,item in zip(TASKS,raw['questions'],strict=True):
        assert (desk/(k+'.json')).read_bytes()==encoded(item) and item['id']==k
        copy=dict(item)
        assert copy.pop('sha256')==sha(encoded(copy)) and item['model']==MODEL
        assert len(item['tokens'])==16 and item['text']==TASKS[k]
    assert (run/'health').read_text().strip()=='ok' and (run/'status').read_text().strip()=='0'
    logs=read_run(run/'events.jsonl')
    m=read_run(run/'monitor.jsonl')
    assert min(x['min'] for x in m)>32*GIB and max(x['peak'] for x in m)>0
    assert abs(logs[0]['at']-m[0]['at'])<10000 and abs(logs[-1]['at']-m[-1]['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(m,m[1:]))
    assert all(x['at']<=y['at'] for x,y in zip(logs,logs[1:]))
    for e in logs:
        if 'peak' in e:
            assert 0<=e['live']<=e['peak']<=13*GIB and e['avail']>32*GIB and e['gtt']>12*GIB
    stream=iter(e for e in logs if e['event']!='progress')
    def take(kind,**pairs):
        e=next(stream,None)
        assert e and e['event']==kind,(kind,e and e['event'])
        for f,value in pairs.items():
            assert e[f]==value,(kind,f,value,e[f])
        return e
    def recall(phase):
        a=take('recall',arm='chat',phase=phase)['report']
        return [(choice(y,c['options']),y['hash']) for y,c in zip(a,raw['recall'],strict=True)]
    start=take('setup',source=worker,model=MODEL,input=DATA,streamed=False,backend='amd')
    assert start['sequence'] in ('0','1')
    take('loaded',bank=BANK,resident=DEVICE,staged=DEVICE)
    take('audit',phase='before',digest=BANK,bytes=DEVICE)
    ready=take('pipeline')
    root=take('root',visits=3000*48,
        ticket=key([['private','chat'],DATA,MODEL,start['bankID'],key(raw['chat'])]))
    digest(root['history'])
    old=recall('old')
    calls=[]
    compared=0
    mismatches=[]
    stock_fail=[]
    timer=[]
    extras=[]
    for rank,i in enumerate(order(64,16140)):
        ctx=dict(rank=rank,i=i)
        q=raw['cases'][i]
        n=len(q['ids'])+len(raw['prefix'])
        d=take('draft',**ctx,n=n,visits=48*n,entry=key(q))
        digest(d['history'])
        trials={}
        schedule=[(ARMS[t],[0,1,2,3]) for t in order(3,16141,rank)]
        if rank==0:
            schedule+=[('set'+str(v),[j for j in (3,2,1,0) if v&(1<<j)]) for v in range(1,15)]
        elif rank%8==0:
            schedule+=[('partial',[j for j in (3,2,1,0) if j!=(rank//8)%4])]
        if rank%8==0:schedule+=[('reverse',[3,2,1,0])]
        for name,which in schedule:
            r=take('trial',**ctx,arm=name,which=which)
            pieces=r['details']
            k=len(which)
            assert 0<=r['bind']<=r['wall'] and len(pieces)==(k if name=='serial' else 1)
            fields=[]
            for y in pieces:
                length=16 if name=='serial' else k*16
                assert y['job']==dict(n=length,width=0 if name in ('serial','flat') else 16,
                                      attention=48,scale=96,convolution=192,slots=48)
                assert y['n']==length and y['visits']==48*length and len(y['fields'])==length//16
                assert y['head']>=0 and y['hidden']>=0
                digest(y['routes'])
                for item in y['fields']:choice(item,['0','1'])
                fields.extend(y['fields'])
            trials[name]=dict(wall=r['wall'],bind=r['bind'],results=dict(zip(which,fields,strict=True)),
                              active=r['before']!=r['after'])
        ok=take('checked',**ctx,history=d['history'])
        j=rank%4
        ref=take('stock',**ctx,j=j,n=16,visits=768)
        choice(ref['field'],['0','1'])
        solo=trials['serial']['results']
        source=ref['field']['hash']==solo[j]['hash']
        if not source:stock_fail.append(i)
        errs=[]
        for method,trial in trials.items():
            if method in ('serial','flat'):continue
            for pos,field in sorted(trial['results'].items()):
                compared+=1
                if field['hash']!=solo[pos]['hash']:
                    errs.append([method,pos,field['chosen']!=solo[pos]['chosen']])
        take('parity',**ctx,source=source,mismatches=errs)
        if errs:mismatches.append([i,errs])
        aid='a'+str(rank+1)
        take('observed',status='completed',attemptId=aid,participantId='local-owner',
             threadId='read-questions',adapterIdentities=[],modelIdentity='sha256:'+MODEL,error=None)
        end=take('settled',attemptId=aid,context=ctx)
        shared=d['load']+d['read']+d['verify']+ok['verify']
        assert shared+sum(v['wall'] for v in trials.values())+ref['wall']<=end['wall']+.01
        timer.append(dict(shared=shared,load=d['load'],read=d['read'],verify=d['verify']+ok['verify'],
                          scheduler=end['wall'],stock=ref['wall']))
        extras.append(sum(v['wall'] for k,v in trials.items() if k not in ARMS))
        calls.append((i,trials))
        if not source or errs or (start['sequence']=='1' and rank==1):break
    n=len(calls)
    assert recall('restored')==old
    short=bool(stock_fail or mismatches)
    take('restored',completed=n,short=short,history=root['history'])
    take('closed',opens=1,closes=1,attempts=n,seen=n)
    take('audit',phase='after',digest=BANK,bytes=DEVICE)
    finish=take('complete')
    assert next(stream,None) is None
    report=dict(count=n,logits_compared=compared,changed=mismatches,stock_fail=stock_fail,
                facts=[x[0] for x in old],root=root['history'],setup_ms=ready['elapsed'],
                chat_ms=root['prefill']+root['save'],elapsed_ms=finish['elapsed'],
                device=max(e.get('peak',0) for e in logs),rss=max(e.get('rss',0) for e in logs),
                host_image=root['bytes'],extra_ms=summary(extras),
                shared_ms={k:summary(t[k] for t in timer) for k in timer[0]})
    report['timing_ms']={}
    for k in ARMS:
        qs=[t[k] for i,t in calls]
        report['timing_ms'][k]=dict(question=summary(q['wall'] for q in qs),
            validate=summary(q['bind'] for q in qs),busy=sum(q['active'] for q in qs),
            charged=summary(v['wall']+t['shared'] for v,t in zip(qs,timer,strict=True)))
    if n!=64 or short:return report
    assert start['sequence']=='0'
    base=ROOT.parent/'preview'
    rows=load(base/'requests.json')
    assert len(rows)==len(raw['cases'])==64
    target=load(base/'judge.json')
    assert target==load(base/'author.json')
    answers={k:{rows[i]['id']:''.join(t[k]['results'][j]['chosen'] for j in range(4)) for i,t in calls}
             for k in ARMS}
    assert answers['serial']==answers['fork']
    report.update(decisions=answers,quality={k:score(rows,target,v) for k,v in answers.items()})
    t=report['timing_ms']
    gain=1-t['fork']['charged']['total']/t['serial']['charged']['total']
    report.update(saving=gain,engineering_pass=gain>=.05,
        different_in_chain=sum(v!=answers['flat'][k] for k,v in answers['fork'].items()))
    return report


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
