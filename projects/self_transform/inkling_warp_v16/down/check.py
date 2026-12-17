"""Audit all observed tokens and forks before fitting or interpreting a score."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import json
import time
import numpy as np
import torch

from model import BYTES, SHAPE, fixed, check_reconstruction
from chronology import digest, packed
from records import check
from score import read
from verify import FILES, MODES, MODEL, BANK, CHAT, key, sha, choice, parse, GIB

SOURCE='103174744df2941301d5c856e9656a116cec2981645ba147ee57a304f2bff446'
BANK_ID='185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847'


def observed(out,packet,queues,weights,original):
    start=time.monotonic_ns()
    check(out)
    p=read(packet)
    mode=p['mode']
    idx=MODES.index(mode)
    pin=digest(packet.read_bytes())
    assert pin==FILES[idx] and mode in ('smoke','plain','cache')
    practice=mode=='smoke'
    count,n,limit=(2,6,4) if practice else (20,480,320)
    steps=n+count
    assert len(p['cases'])==n and len(p['feedback'])==limit
    target=None
    if not practice:
        with ZipFile(queues/(mode+'.zip')) as src:
            a=(json.loads(v) for v in src.read('stream/events.jsonl').splitlines())
            target=[v for v in a if v['event']=='predicted']
            assert len(target)==steps
    if original:
        s=out/'samples.f32'
        assert s.stat().st_size==steps*3*BYTES
        blocks=np.memmap(s,mode='r',dtype='<f4',shape=(steps,3,SHAPE))
    logs=parse(out/'events.jsonl')
    mon=parse(out/'monitor.jsonl')
    assert abs(logs[0]['at']-mon[0]['at'])<10000 and abs(logs[-1]['at']-mon[-1]['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(mon,mon[1:]))
    assert min(e['min'] for e in mon)>32*GIB and max(e['peak'] for e in mon)>0
    assert all(y['at']>=x['at'] for x,y in zip(logs,logs[1:]))
    for v in logs:
        if 'peak' in v:
            assert v['avail']>32*GIB and v['gtt']>12*GIB and 0<=v['live']<=v['peak']<=13*GIB
    events=iter(x for x in logs if x['event']!='progress')
    def take(event,**kwargs):
        v=next(events)
        assert v['event']==event,(event,v['event'])
        for k,x in kwargs.items():
            assert v[k]==x,(event,k,v[k],x)
        return v
    def ticket(label,ids):
        return key([['job',label],pin,MODEL,BANK_ID,key(ids)])
    def verify_count(v,n):
        assert v['n']==n and v['visits']==48*n and sha(v['routes'])
    def probe(phase):
        r=take('recall',phase=phase,arm='chat')['report']
        assert [choice(t,x['options']) for t,x in zip(r,p['recall'],strict=True)]==['unit','local']
        return r
    take('setup',sequence=str(idx),input=pin,source=SOURCE,model=MODEL,bankID=BANK_ID,backend='amd',streamed=False)
    take('loaded',resident=7835222016,staged=7835222016,bank=BANK)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    boot=take('pipeline')
    chat=p['chat']
    root=take('root',history=CHAT,ticket=ticket('chat',chat))
    verify_count(root,3000)
    before=probe('old')
    shared=chat+p['role']
    role=take('role',ticket=ticket('role',shared))
    verify_count(role,len(p['role']))
    labels=p['feedback']
    grammar=p['grammar']
    tokens=grammar['tokens']
    p1,p2=grammar['parts']
    assert len(p1)==4 and len(p2)==3
    captured=[]
    headers={}
    native=[]
    answers=[]
    markers=[]
    usage=0
    wall=[]
    feedback=[]
    alternative=[]
    activity=0
    for k,i in enumerate([*range(n),*range(limit,limit+count)]):
        again=k>=n
        req=p['cases'][i]
        job=req['job']
        entry=headers.get(job,shared)
        head=[] if job in headers else p['headers'][job]
        item=head+req['message']+p1
        prefix=entry+item
        bank='role' if job not in headers else 'feedback'
        t=take('fork',i=i,job=job,repeat=again,source=key(req),offset=k*3*BYTES,
               prefix=ticket(bank,entry),saved=ticket('handoff',prefix))
        fields=t['answers']
        assert sha(t['history']) and len(fields)==3 and sha(t['tag'])
        for z,l in zip(fields,[len(item),4,4],strict=True):
            verify_count(z,l)
            assert sha(z['hash']) and 0<z['restore']<=z['wall']
        valid=[choice(z['reply'],['0','1']) for z in fields]
        expected=valid[0]+valid[int(valid[0])+1]
        assert expected==t['voted']
        if target is not None:
            ref=target[k]
            assert (ref['i'],ref['job'],ref['repeat'])==(i,job,again)
            assert ref['fields']==[fields[0]['reply'],fields[int(valid[0])+1]['reply']]
        if original:
            assert digest(blocks[k].tobytes())==t['tag']
            for x,y in zip(blocks[k],fields,strict=True):
                assert digest(x.tobytes())==y['hash']
        usage+=sum(z['n'] for z in fields)
        activity+=t['provider']!=t['after']
        pilot=2-int(valid[0])
        alternative.append(fields[pilot]['wall'])
        answers.append([z['reply']['scores'] for z in fields])
        native.append(expected)
        markers.append(t['tag'])
        item_hash=key([(z['hash'],z['reply'],z['routes']) for z in fields])
        if again:
            assert captured[i]==item_hash
        else:
            captured.append(item_hash)
        aid='a'+str(k+1)
        take('observed',attemptId=aid,threadId='answer-forks',participantId='local-owner',
             status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        z=take('settled',attemptId=aid,context=dict(i=i,repeat=again))
        assert z['wall']>=t['wall']>0
        wall.append(z['wall'])
        lab=labels[i] if i<limit else None
        f=take('feedback',i=i,job=job,repeat=again,label=lab)
        feedback.append(f['ms'])
        if mode!='plain' and lab is not None:
            tail=[tokens[lab[0]]]+p2+[tokens[lab[1]]]+grammar['end']
            headers[job]=prefix+tail
            v=f['updated']
            assert v['ticket']==ticket('feedback',headers[job]) and sha(v['history'])
            verify_count(v,len(tail))
        else:assert f['updated'] is None
        if k+1==limit:
            assert probe('after-learning')==before
            take('checkpoint',history=CHAT,count=limit)
    take('repeated',n=count,count=steps)
    assert probe('restored')==before
    end=take('restored',count=steps,history=CHAT)
    take('closed',attempts=steps,seen=steps,opens=1,closes=1)
    take('audit',phase='after',bytes=7835222016,digest=BANK)
    done=take('complete')
    assert next(events,None) is None
    report=dict(mode=mode,branches=3*steps,original=n,repeated=count,model=MODEL,source=SOURCE,input=pin,
       resident_experts=7835222016,probes=key(before),history=CHAT,trace=key(markers),base=key(native),
       elapsed_ms=done['elapsed'],boot_ms=boot['elapsed'],thread_ms=root['ms'],role_ms=role['ms'],
       request_ms=sum(wall[:n]),feedback_ms=sum(feedback),repeat_ms=sum(wall[n:]),first_16_ms=sum(wall[:limit]),
       later_ms=sum(wall[limit:n]),instrumented_other_branch_ms=sum(alternative),recovery_ms=end['ms'],
       observed_tokens=usage,observed_bytes=steps*3*BYTES,overlap=activity,
       history_max=end['maxHost'],tracked_gpu=max(x.get('peak',0) for x in logs),rss=max(x.get('rss',0) for x in logs))
    if original:
        assert weights is not None
        errors=[]
        for lo in range(0,steps,16):
            group=blocks[lo:lo+16]
            scores=np.array(answers[lo:lo+16]).reshape(-1,2)
            errors.append(check_reconstruction(group,scores,weights))
        mm,sm,changed=max(x[0] for x in errors),max(x[1] for x in errors),sum(x[2] for x in errors)
        report['local']=dict(worst_mix=mm,worst_logit=sm,changed=changed,check_ns=time.monotonic_ns()-start,
                             valid=sm<.005 and changed==0)
    return report


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    torch.set_num_threads(1)
    args=argparse.ArgumentParser()
    for label in ('out','packet','queues','dest'):args.add_argument(label,type=Path)
    args.add_argument('--raw',nargs=2,type=Path)
    a=args.parse_args()
    w=fixed(*(f.read_bytes() for f in a.raw)) if a.raw else None
    result=observed(a.out,a.packet,a.queues,w,bool(a.raw))
    with a.dest.open('xb') as file:file.write(packed(result))
    print(result['mode'],result['branches'],result.get('local','Trace only'))
    if a.raw:assert result['local']['valid']
