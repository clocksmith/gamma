"""Check a complete or practice cache worker, rebuilding each lesson independently."""
from collections import Counter
from pathlib import Path
from statistics import median
from zipfile import ZipFile
import argparse
import json
import math
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from verify import MODEL,BANK,CHAT,GIB,choice,key,sha,FILES
from chronology import order,digest,packed
from score import score,read
from package import short,INPUT

WORKER='861296d40ffa8db999b8d53c01211cffc5ca0bc6d15a145fb80cdaa836c443ba'
PRIOR='e525be76883975a65519dc39160c04481a9f0e370e8fe89f8a9db1143bd30e95'
TRUTH='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
AUX=3833856
RATE=196608


def lesson(pack,job,rows):
    n=pack['headers'][job]
    header=b'JOBS001\0'+bytes.fromhex(MODEL+pack['profile']+pack['jobs'][job])
    words=[len(rows),len(n),*n]
    for msg,label in rows:
        words.extend([len(msg),int(label,2),*msg])
    b=header+b''.join(int(x).to_bytes(3,'little') for x in words)
    return b+bytes.fromhex(digest(b))


def moments(a):
    s=sorted(a)
    return dict(n=len(s),ms=sum(a),median=median(s),p95=s[math.ceil(.95*len(s))-1],maximum=s[-1])


def load(path):
    return [json.loads(x) for x in path.read_bytes().splitlines()]


def compare(root,events):
    src=root/'queues/cache.zip'
    assert digest(src.read_bytes())==PRIOR
    with ZipFile(src) as z:
        base=[json.loads(s) for s in z.read('stream/events.jsonl').splitlines()]
        grade=json.loads(z.read('stream/predictions.json'))
        totals=json.loads(z.read('stream/report.json'))
    def subset(seq,k):
        return [x for x in seq if x['event']==k]
    counts={}
    for k,fields in dict(root='history ticket routes n',role='history ticket routes n',
                           recall='phase report',predicted='i repeat job digest prefix prefixSize fields n offset tag routes',
                           feedback='i repeat label changed stored',checkpoint='history',restored='history').items():
        actual=subset(events,k)
        counts[k]=len(actual)
        for i,(x,y) in enumerate(zip(actual,subset(base,k),strict=True)):
            for f in fields.split():
                if f=='stored' and x[f]:
                    for p in ['prior','next','signature','bytes','n','visits','routes']:
                        assert x[f][p]==y[f][p],(k,i,f,p)
                else:assert x[f]==y[f],(k,i,f)
    assert counts['predicted']==counts['feedback']==500
    for e in subset(events,'predicted'):
        item=order()[e['i']][2]
        for k,f in [('base','base'),('small','prediction')]:
            assert grade[k][item]==e['proposed']['small'][f],(e['i'],k)
    return dict(matched=counts,original=totals,
        old_at_checkpoint=subset(base,'feedback')[319]['host'],
        old_settled_ms=moments([a['wall']+b['elapsed'] for a,b in zip(subset(base,'settled'),subset(base,'feedback'),strict=True)][320:480]))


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
    assert not jet or quick
    limit=3.5 if jet else 32
    assert min(x['min'] for x in monitor)>limit*GIB and max(x['peak'] for x in monitor)>0
    for x in full:
        if 'peak' in x:
            assert 0<=x['live']<=x['peak']<=13*GIB and x['avail']>limit*GIB
            if not jet:assert x['gtt']>12*GIB
        if 'visits' in x:assert x['visits']==x['n']*48 and sha(x['routes'])
    ev=iter(x for x in full if x['event']!='progress')
    def take(event,**kwargs):
        x=next(ev)
        assert x['event']==event,(x['event'],event)
        for k,v in kwargs.items():
            assert x[k]==v,(event,k,x[k],v)
        return x
    setup=take('setup',sequence='0' if quick else '2',source=WORKER,model=MODEL,input=pin,
               backend='nvidia' if jet else 'amd',streamed=jet)
    take('loaded',bank=BANK,resident=7835222016,staged=7835222016)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    boot=take('pipeline')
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
        assert predicted['steps']==n and predicted['base']==result
        assert predicted['bytes']==2*(144+456*n)
        if n:assert predicted['checksums']==calibration[job]
        assert all(math.isfinite(v) for v in predicted['scores'])
        assert predicted['prediction']==''.join(str(int(v>0)) for v in predicted['scores'])
        attempt='a'+str(j+1)
        take('observed',attemptId=attempt,threadId='user-feedback',participantId='local-owner',
            status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        s=take('settled',attemptId=attempt,context=dict(i=i,repeat=again))
        target=labels[i] if i<train else None
        f=take('feedback',label=target,i=i,repeat=again,changed=target is not None and result!=target)
        assert 0<evt['load']<=evt['wall']<=s['wall']
        loads.append(evt['load'])
        costs.append(s['wall']+f['elapsed'])
        if target is not None:
            perjob[job]+=costs[-1]
            fit[job]+=f['elapsed']+evt['spans'][0]['archive']+predicted['full']
            taught.append(f['elapsed'])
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
        assert after['size']==2*(144+456*len(rows[job]))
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
    assert len(rows)==jobs and all(len(q)==rounds for q in rows.values())
    repeats=take('repeated',n=repeat,count=attempts)
    state=sorted([[pack['jobs'][j],*calibration[j]] for j in rows])
    catalog=take('catalog',kind='small',digest=key(state),jobs=jobs,bytes=jobs*2*(144+rounds*456))
    if original:
        for j in rows:
            assert (run/(j+'.local')).read_bytes()==lesson(pack,j,rows[j])
            for k,h in enumerate(calibration[j]):
                assert digest((run/'catalog'/f'{j}-{k}-small.bin').read_bytes())==h
    x=min(rows)
    cold=take('reimport',job=x,count=rounds,ticket=tickets[x],n=len(current[x])-len(common),history=images[x])
    assert cold['pages']['retained']['slots']==jobs+2
    assert recall('restored')==before
    restored=take('restored',history=history,count=attempts)
    take('closed',attempts=attempts,seen=attempts,opens=1,closes=1)
    freed=take('released')
    assert freed['retained']['bufferBytes']==freed['retained']['slots']==0
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    finish=take('complete')
    assert next(ev,None) is None
    out=dict(backend=setup['backend'],history=history,setup=boot['elapsed'],elapsed=finish['elapsed'],
        answers=total*2,late=total-train,entries=jobs,repeated=repeat,attempts=attempts,
        original_samples_bytes=stride*attempts,expert_bytes=7835222016,
        after_learning=active,peaks=freed['peaks'],storage=checkpoint['written'],corrector_bytes=catalog['bytes'],
        transfer={k:freed[k] for k in ('read','write','copied','once','stagingPeak','saveMs','restoreMs','verifyMs')},
        removal_ms=restored['ms'],repeat_ms=repeats['ms'],thread_ms=root_event['ms'],role_ms=role['ms'],
        cold={k:cold[k] for k in ('job','n','ms','load','share','read','store','verify')},
        sizes=sizes,feedback=moments(taught),all_in_per_job_ms=perjob,adaptation_subset_ms=fit,
        request=moments(costs[train:total]),warm_load=moments(loads[train:total]),
        peak_device=max(e.get('peak',0) for e in full),rss=max(e.get('rss',0) for e in full),
        provider=sum(e['before']!=e['after'] for e in raw_answers),peak_worker=max(e['peak'] for e in monitor))
    if not quick:
        out.update(compare(root,full))
        out['buffer_target']=bool(active['bufferBytes']*2<=out['old_at_checkpoint'] and
            freed['peaks']['bufferBytes']<out['original']['max_snapshot_bytes'])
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
    if not a.smoke:print(out['matched'],out['buffer_target'],out.get('scores'))
    if a.out:
        with a.out.open('xb') as f:f.write(packed(out))
