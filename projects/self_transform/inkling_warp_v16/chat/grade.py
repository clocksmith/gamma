"""Recompute visible transcripts and every job decision from public development artifacts."""
from pathlib import Path
from statistics import median
import json
import sys
from zipfile import ZipFile

from prepare import HERE, MODEL, packed, digest, lesson
from records import check
from verify import CHAT, BANK, GIB, key, sha, choice, parse

BANK_ID='185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847'
BURDEN=15670444032
BOUND=13*GIB+BURDEN//2


def grade(run,path,prior):
    check(run)
    p=json.loads(path.read_bytes())
    n=len(p['jobs'])
    small=n==2
    assert n in (2,20)
    pin=digest(path.read_bytes())
    mode='smoke' if small else 'plain'
    assert p['mode']==mode
    labels=(HERE/(mode+'.sha256')).read_text().splitlines()
    assert pin==labels[1].split()[0]
    source=labels[2].split()[0]
    with ZipFile(prior) as f:
        payload=f.read('events.jsonl')
        assert digest(payload)+'  events.jsonl' in f.read('checks.sha256').decode().splitlines()
        previous=list(map(json.loads,payload.splitlines()))
    prev=(HERE.parent/'notes'/('own01.sha256' if small else 'own02.sha256')).read_text().splitlines()
    assert previous[0]['input']==prev[1].split()[0] and previous[0]['source']==prev[2].split()[0]
    assert previous[-1]['event']=='complete'
    reference={r['source']:r for r in previous if r['event']=='answer' and not r['repeat']}
    oldjobs={r['job']:r for r in previous if r['event']=='activation'}
    assert len(reference)==(2 if small else 160) and len(oldjobs)==n
    src=json.loads((HERE.parent/'receipts/queues/cache.json').read_bytes())
    owner='local-owner'
    g=p['grammar']
    inputs={}
    for j in p['jobs']:
        assert digest(lesson(src,j))==p['approval'][j]
        ids=p['role']+p['headers'][j]
        for request,votes in zip(src['cases'][:320],src['feedback'],strict=True):
            if request['job']!=j:continue
            ids+=request['message']+g['parts'][0]+[g['tokens'][votes[0]]]+g['parts'][1]+[g['tokens'][votes[1]]]+g['end']
        inputs[j]=ids

    timeline=parse(run/'events.jsonl')
    monitor=parse(run/'monitor.jsonl')
    assert min(m['min'] for m in monitor)>32*GIB and max(m['peak'] for m in monitor)>0
    assert abs(timeline[0]['at']-monitor[0]['at'])<10000 and abs(timeline[-1]['at']-monitor[-1]['at'])<15000
    assert all(0<v['at']-u['at']<15000 for u,v in zip(monitor,monitor[1:]))
    assert all(u['at']<=v['at'] for u,v in zip(timeline,timeline[1:]))
    for e in timeline:
        if 'peak' in e:
            assert e['peak']<=BOUND and e['avail']>32*GIB and e['gtt']>12*GIB
        if 'visits' in e:
            assert e['visits']==48*e['n'] and sha(e['routes']) and e['upload']==0
    rows=iter(e for e in timeline if e['event']!='progress')
    def take(kind,**attrs):
        e=next(rows)
        assert e['event']==kind,(kind,e['event'])
        for k,v in attrs.items():assert e[k]==v,(kind,k,e[k],v)
        return e
    def ticket(name,ids):
        return key([name,pin,MODEL,BANK_ID,key(ids)])
    def see(phase,more=True):
        original=take('recall',arm='chat',phase=phase)['report']
        extra=take('recent',phase=phase)['report'] if more else []
        result=original+extra
        items=p['recall']+(p['later'] if more else [])
        votes=[choice(y,q['options']) for y,q in zip(result,items,strict=True)]
        return votes,result
    take('setup',sequence='0' if small else '1',input=pin,model=MODEL,bankID=BANK_ID,
         backend='amd',source=source,streamed=False,limit=BOUND)
    take('loaded',bank=BANK,resident=BURDEN,staged=0)
    take('audit',phase='before',digest=BANK,bytes=BURDEN)
    boot=take('pipeline')['elapsed']
    transcript=p['chat'][:]
    root=take('root',ticket=ticket(['job','chat'],transcript),history=CHAT,n=3000)
    initial=see('old',False)
    assert initial[0]==['unit','local']
    attempts=0
    active={}
    loaded=[]
    matched=set()
    results={}
    cold=[]
    warm=[]
    interventions=[]
    accepted=[]
    state=CHAT
    def ask(i,action,skip=-1):
        nonlocal attempts
        turn=p['turns'][i]
        assert turn['indices']==([i] if i<n else [n+2*(i-n),n+2*(i-n)+1])
        items=[x for m,x in enumerate(turn['indices']) if not (action=='survivor' and m==skip)]
        attempts+=1
        aid='a'+str(attempts)
        context={'i':i,'action':action,'skip':skip,'revision':state}
        response=[]
        interrupted=action=='cancel'
        for k,index in enumerate(items):
            item=p['cases'][index]
            j=item['job']
            coldstart=j not in active
            if coldstart:
                assert action in ('reload','accept')
                ids=inputs[j]
                label=p['approval'][j]
                proof=ticket(['local',owner,j,label],ids)
                origin=take('active',job=j,digest=label,n=len(ids),examples=16,ticket=proof,
                            sourceBytes=len(lesson(src,j)),history=oldjobs[j]['history'])
                assert origin['bytes']==oldjobs[j]['bytes'] and origin['meta']==4*len(ids)+64
                active[j]=origin
                loaded.append(origin)
                assert origin['host']==sum(x['bytes']+x['meta'] for x in active.values())
            prefix=active[j]['ticket']
            if interrupted and k==1:
                esc=take('interrupted',i=i,revision=state)
                assert sha(esc['first'])
                if index in results:assert esc['first']==results[index]['fields'][0]['hash']
                break
            length=len(item['message'])+sum(map(len,g['parts']))+1
            row=take('advice',job=j,cold=coldstart,n=length,prefix=prefix)
            assert 0<=row['load']<=row['ms']
            result={a:row[a] for a in ('job','fields','prefix','routes')}
            assert len(row['fields'])==2
            for r in row['fields']:choice(r,['0','1'])
            if index in results:assert results[index]==result
            results[index]=result
            if not small or index<n:
                base=reference[key(item)]
                assert all(row[name]==base[name] for name in ('job','fields','routes','n'))
                matched.add(index)
            response.append(result)
        take('observed',attemptId=aid,threadId='current-work',participantId=owner,
             modelIdentity='sha256:'+MODEL,adapterIdentities=[],
             status='cancelled' if interrupted else 'completed',
             error='Stop after one decision on second job' if interrupted else None)
        time=take('settled',attemptId=aid,context=context)['wall']
        return response,time
    for i,turn in enumerate(p['turns']):
        if i in {n,len(p['turns'])-1}:
            before=see('pre-'+str(i))
            ask(i,'cancel')
            assert see('post-'+str(i))==before
            both,_=ask(i,'preview')
            skip=int(i!=n)
            drop=both[skip]['job']
            del active[drop]
            solo,_=ask(i,'survivor',skip)
            assert solo==[both[1-skip]]
            more,_=ask(i,'reload')
            assert more==both
            z=take('challenge',i=i,skip=skip,removed=drop,prior=state,preview=key(both),
                   remaining=key(solo),reloaded=key(both))
            interventions.append({field:z[field] for field in ('i','removed','cancellationAndProbes','previewMs',
                                                              'disableAndTest','aloneMs','reloadMs','ms')})
        reply,elapsed=ask(i,'accept')
        bits=''.join(f['chosen'] for pair in reply for f in pair['fields'])
        suffix=turn['request']+turn['answers'][bits]
        transcript+=suffix
        a=take('accepted',i=i,prior=state,transcript=key(transcript),appended=key(suffix),n=len(suffix),
               length=len(transcript),bits=bits,jobs=[r['job'] for r in reply],answer=key(reply),
               jobsBytes=sum(r['bytes']+r['meta'] for r in active.values()))
        assert sha(a['history']) and state!=a['history'] and a['ask']>=elapsed
        assert abs(a['ms']-sum(a[k] for k in ('ask','restore','append','check')))<2
        state=a['history']
        accepted.append(a)
        (cold if i<n else warm).append(a['ms'])
    assert len(matched)==(n if small else 2*n) and len(results)==2*n
    assert len(active)==n and len(loaded)==n+len(interventions)
    closed=see('with-jobs')
    assert see('without-jobs')==closed
    gone=take('removed',jobBytes=0,history=state)
    for i,entry in enumerate(accepted):take('replay',i=i,length=entry['length'],history=entry['history'])
    assert see('clean')==closed
    clean=take('reconstructed',history=state)
    assert see('restored',False)==initial
    release=take('restored',history=CHAT)
    take('closed',opens=1,closes=1,attempts=attempts,seen=attempts)
    freed=take('released')
    assert freed['retained']['slots']==freed['retained']['bufferBytes']==0
    take('audit',phase='after',digest=BANK,bytes=BURDEN)
    end=take('complete')
    assert next(rows,None) is None
    return dict(input=pin,source=source,reference=digest(prior.read_bytes()),attempts=attempts,
        applications=len(results),matched=len(matched),turns=len(accepted),thread=len(transcript),
        transcript=key(transcript),final_history=state,base_history=CHAT,probe_choices=closed[0],
        probe_hash=key(closed[1]),challenges=interventions,answer_bits=[x['bits'] for x in accepted],
        total_ms=end['elapsed'],boot_ms=boot,root_ms=root['ms'],remove_ms=gone['ms'],
        recover_ms=release['ms'],verify_ms=clean['ms'],first_median=median(cold),pair_median=median(warm),
        accepted_ms=sum(cold+warm),ask_ms=sum(a['ask'] for a in accepted),
        commit_ms=sum(a['restore']+a['append']+a['check'] for a in accepted),
        observed_overlap=sum(a['before']!=a['after'] for a in accepted),
        load_ms=sum(a['ms'] for a in loaded),peak_gpu=max(a.get('peak',0) for a in timeline),
        peak_rss=max(a.get('rss',0) for a in timeline),job_memory=max(a['jobsBytes'] for a in accepted),
        verified_chat=clean['bytes'],peak_chat=freed['peaks']['bufferBytes'],
        combined_high=max(a['jobsBytes']+a['peaks']['bufferBytes'] for a in accepted),
        files=sum(a['sourceBytes'] for a in loaded[:n]))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    run,path,prior,dest=map(Path,sys.argv[1:])
    table=grade(run,path,prior)
    with dest.open('xb') as f:f.write(packed(table))
    print({k:table[k] for k in ('turns','applications','matched','probe_choices','pair_median','total_ms','thread')})
