"""Check the physical worker by reconstructing the exact histories from ordered feedback."""
from collections import Counter
from pathlib import Path
import argparse
import json
import math
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'branch'))
from verify import MODEL,BANK,CHAT,GIB,choice,key,sha,FILES
from chronology import order,digest,packed
from score import score,read
from package import short,INPUT
from check import load,lesson,moments,AUX,RATE,TRUTH

WORKER='550ab310e7ffacb4edd7e3e663fe969c35199253db3aeae78552aa54aa702426'


def verify(root,run,quick=False,original=False,truth=None):
    raw=(root/'queues/cache.json').read_bytes()
    assert digest(raw)==INPUT
    if quick:raw=short(raw)
    pin=digest(raw)
    assert pin==FILES[0 if quick else 2]
    pack=json.loads(raw)
    cases=pack['cases']
    labels=pack['feedback']
    total=len(cases)
    train=len(labels)
    jobs=2 if quick else 20
    repeat=jobs
    rounds=2 if quick else 16
    assert train==jobs*rounds
    attempts=total+repeat
    assert (run/'status').read_text().strip()=='0' and (run/'health').read_text().strip()=='ok'
    full=load(run/'events.jsonl')
    monitor=load(run/'monitor.jsonl')
    assert all(x['at']<=y['at'] for x,y in zip(full,full[1:]))
    assert all(0<y['at']-x['at']<15000 for x,y in zip(monitor,monitor[1:]))
    assert abs(full[0]['at']-monitor[0]['at'])<10000 and abs(full[-1]['at']-monitor[-1]['at'])<15000
    jet=full[0]['backend']=='nvidia'
    assert not jet
    limit=3.5 if jet else 32
    assert min(x['min'] for x in monitor)>limit*GIB and max(x['peak'] for x in monitor)>0
    for x in full:
        if 'peak' in x:
            assert 0<=x['live']<=x['peak']<=13*GIB+7835222016 and x['avail']>limit*GIB
            if not jet:assert x['gtt']>12*GIB
        for w in [x,x.get('stored')]:
            if w and 'visits' in w:
                assert w['visits']==w['n']*48 and sha(w['routes']) and w['upload']==0
                assert w['dispatchGroups']%48==0 and 0<w['dispatchGroups']<=w['visits']
    ev=iter(x for x in full if x['event']!='progress')
    def take(event,**kwargs):
        x=next(ev)
        assert x['event']==event,(x['event'],event)
        for k,v in kwargs.items():
            assert x[k]==v,(event,k,x[k],v)
        return x
    setup=take('setup',sequence='0' if quick else '2',source=WORKER,model=MODEL,input=pin,
               backend='nvidia' if jet else 'amd',streamed=jet)
    take('loaded',bank=BANK,resident=15670444032,staged=0)
    take('audit',phase='before',digest=BANK,bytes=15670444032)
    boot=take('pipeline')
    assert setup['limit']==13*GIB+7835222016 and setup['maxBinding']>=679477248
    def ticket(label,row):
        return key([['job',label],pin,MODEL,setup['bankID'],key(row)])
    def recall(phase):
        r=take('recall',phase=phase,arm='chat')['report']
        assert [choice(x,q['options']) for x,q in zip(r,pack['recall'],strict=True)]==['unit','local']
        return r
    chat=pack['chat']
    root_event=take('root',ticket=ticket('chat',chat),n=3000,bytes=269910016)
    history=root_event['history']
    assert sha(history)
    if not jet:assert history==CHAT
    before=recall('old')
    common=chat+pack['role']
    role=take('role',ticket=ticket('role',common),n=62,bytes=271941632)
    assert sha(role['history'])
    tokens=pack['grammar']['tokens']
    start,between=pack['grammar']['parts']
    end=pack['grammar']['end']
    observed=Counter()
    counters=Counter()
    rows={}
    current={}
    tickets={}
    images={}
    sizes={}
    calibration={}
    raw_answers=[]
    answered=[]
    costs=[];loads=[];taught=[];fit=Counter();perjob=Counter()
    samples=(run/'samples.f32').read_bytes() if original else None
    stride=2*55296
    if original:assert len(samples)==attempts*stride
    for j,i in enumerate([*range(total),*range(train,train+repeat)]):
        again=j>=total
        case=cases[i]
        job=case['job']
        ids=current.get(job,common)
        n=len(rows.get(job,[]))
        query=([] if n else pack['headers'][job])+case['message']+start
        width=len(query)+1+len(between)
        evt=take('predicted',i=i,repeat=again,job=job,prefixSize=len(ids),prefix=tickets.get(job,role['ticket']),
                 n=width,offset=j*stride,digest=key(case))
        assert sha(evt['tag'])
        if samples is not None:assert digest(samples[j*stride:(j+1)*stride])==evt['tag']
        result=''.join(choice(q,['0','1']) for q in evt['fields'])
        assert len(result)==2
        predicted=evt['proposed']['small']
        assert predicted['steps']==observed[job] and predicted['base']==result
        assert predicted['bytes']==2*(144+456*observed[job])
        if n:assert predicted['checksums']==calibration[job]
        assert all(math.isfinite(v) for v in predicted['scores'])
        assert predicted['prediction']==''.join(str(int(v>0)) for v in predicted['scores'])
        attempt='a'+str(j+1)
        take('observed',attemptId=attempt,threadId='user-feedback',participantId='local-owner',
            status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        s=take('settled',attemptId=attempt,context=dict(i=i,repeat=again))
        target=labels[i] if i<train else None
        f=take('feedback',label=target,i=i,repeat=again,changed=None if target is None else result!=target)
        assert 0<evt['load']<=evt['wall']<=s['wall']
        loads.append(evt['load'])
        costs.append(s['wall']+f['elapsed'])
        if target is not None:
            perjob[job]+=costs[-1]
            fit[job]+=f['elapsed']+evt['spans'][0]['archive']+predicted['full']
            taught.append(f['elapsed'])
            observed[job]+=1
            novel=not any(a==target for _,a in rows.get(job,[]))
            error=result!=target
            counters['corrections']+=int(error)
            counters['first_pair']+=int(novel)
            counters['both']+=int(novel and error)
            keep=error or novel
            assert f['decision']==dict(error=error,novel=novel,keep=keep)
        else:
            assert f['decision'] is None
            keep=False
        if keep:
            rows.setdefault(job,[]).append((case['message'],target))
            rec=lesson(pack,job,rows[job])
            sizes[job]=len(rec)
            note=f['lesson']
            assert note['n']==n+1 and note['job']==job and note['bytes']==len(rec) and note['digest']==digest(rec)
            state=f['stored']
            left=ids+query
            ending=[tokens[target[0]],*between,tokens[target[1]],*end]
            current[job]=left+ending
            tickets[job]=ticket('feedback',current[job])
            assert state['prior']==ticket('handoff',left) and state['next']==tickets[job]
            assert state['visits']==48*len(ending) and sha(state['signature'])
            images[job]=state['signature']
        else:assert f['stored'] is None and f['lesson'] is None
        assert f['library']==sum(sizes.values())
        expected=root_event['bytes']+(len(pack['role'])*RATE+AUX)
        expected+=sum((len(row)-len(common))*RATE+AUX for row in current.values())
        assert expected==f['host'],(i,f['host'],expected)
        after=f['results']['small']
        assert after['size']==2*(144+456*observed[job])
        calibration[job]=after['after']
        assert (predicted['checksums']==calibration[job])==(target is None)
        if again:
            old=raw_answers[i]
            for field in ['fields','tag','routes','prefix']:assert old[field]==evt[field]
            assert old['proposed']['small']['scores']==predicted['scores']
        else:
            raw_answers.append(evt)
            answered.append((result,predicted['prediction']))
        if j==train-1:
            assert recall('after-learning')==before
            checkpoint=take('checkpoint',i=j,history=history)
            saved=checkpoint['written']
            assert saved['count']==jobs and saved['bytes']==sum(sizes.values())
            active=checkpoint['pages']['retained']
            assert active['slots']==jobs+2 and active['image']==expected
            assert active['ids']==4*(len(chat)+len(common)+sum(map(len,current.values())))
            assert active['bufferBytes']==active['image']+active['scratch']+active['ids']
    assert len(rows)==jobs and all(observed[j]==rounds for j in rows)
    assert sum(map(len,rows.values()))==counters['first_pair']+counters['corrections']-counters['both']
    assert all(0<len(r)<=rounds for r in rows.values())
    repeats=take('repeated',n=repeat,count=attempts)
    state=sorted([[pack['jobs'][j],*calibration[j]] for j in rows])
    catalog=take('catalog',kind='small',digest=key(state),jobs=jobs,bytes=jobs*2*(144+rounds*456))
    if original:
        for j in rows:
            assert (run/(j+'.local')).read_bytes()==lesson(pack,j,rows[j])
            for k,h in enumerate(calibration[j]):
                assert digest((run/'catalog'/f'{j}-{k}-small.bin').read_bytes())==h
    x=min(rows)
    cold=take('reimport',job=x,count=len(rows[x]),ticket=tickets[x],n=len(current[x])-len(common),history=images[x])
    assert cold['pages']['retained']['slots']==jobs+2
    assert recall('restored')==before
    restored=take('restored',history=history,count=attempts)
    take('closed',attempts=attempts,seen=attempts,opens=1,closes=1)
    freed=take('released')
    assert freed['retained']['bufferBytes']==freed['retained']['slots']==0
    take('audit',phase='after',digest=BANK,bytes=15670444032)
    finish=take('complete')
    assert next(ev,None) is None
    out=dict(kept={j:len(r) for j,r in rows.items()},selection=counters,
        feedback_exact=sum(a[0]==b for a,b in zip(answered[:train],labels,strict=True)),
        adjusted_feedback_exact=sum(a[1]==b for a,b in zip(answered[:train],labels,strict=True)),
        practice=moments(costs[:train]),backend=setup['backend'],history=history,setup=boot['elapsed'],elapsed=finish['elapsed'],
        answers=total*2,late=total-train,entries=jobs,repeated=repeat,attempts=attempts,
        original_samples_bytes=stride*attempts,expert_bytes=15670444032,
        after_learning=active,peaks=freed['peaks'],storage=checkpoint['written'],corrector_bytes=catalog['bytes'],
        transfer={k:freed[k] for k in ('read','write','copied','once','stagingPeak','saveMs','restoreMs','verifyMs')},
        removal_ms=restored['ms'],repeat_ms=repeats['ms'],thread_ms=root_event['ms'],role_ms=role['ms'],
        cold={k:cold[k] for k in ('job','n','ms','load','share','read','store','verify')},
        sizes=sizes,feedback=moments(taught),all_in_per_job_ms=perjob,adaptation_subset_ms=fit,
        request=moments(costs[train:total]),warm_load=moments(loads[train:total]),
        peak_device=max(e.get('peak',0) for e in full),rss=max(e.get('rss',0) for e in full),
        provider=sum(e['before']!=e['after'] for e in raw_answers),peak_worker=max(e['peak'] for e in monitor))
    if not quick:
        if truth:
            assert digest(truth.read_bytes())==TRUTH
            pred={name:{key:bits[n] for (_,_,key),bits in zip(order(),answered,strict=True)}
                  for n,name in enumerate(['cache','small'])}
            out['scores']={k:{a:d[a] for a in ['joint','first','second']} for k,d in score(read(truth),pred)['arms'].items()}
    return out


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('run',type=Path)
    parser.add_argument('--original',action='store_true')
    parser.add_argument('--smoke',action='store_true')
    parser.add_argument('--truth',type=Path)
    parser.add_argument('--out',type=Path)
    a=parser.parse_args()
    out=verify(a.root,a.run,a.smoke,a.original,a.truth)
    print({k:out[k] for k in ('backend','elapsed','attempts','entries','after_learning','cold','rss')})
    print(sum(out['kept'].values()),out['selection'],out['feedback_exact'],out.get('scores'))
    if a.out:
        with a.out.open('xb') as f:f.write(packed(out))
