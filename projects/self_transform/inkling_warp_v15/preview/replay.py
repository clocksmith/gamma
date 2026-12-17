"""Verify the whole physical session, independently of predictions or target labels."""
from pathlib import Path
import json
from hashlib import sha256
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'step1'))
from score import digest, choice, BANK, GIB, MODEL, read_run
from worker import REVIEW, SUPPORT

WORKER='dc7157d8ca7db4493a2e78e66e4024bf8b828a3f8768277b880e8f18e632d565'
SAMPLES=55296
NAMES=('plain','fixed','retrieve','suffix')


def key(value):
    return sha256(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def order(size,*salt):
    return sorted(range(size),key=lambda i:key([salt,i]))


def payload(path,mode):
    data=path.read_bytes()
    assert sha256(data).hexdigest()==(REVIEW if mode=='review' else SUPPORT)
    return json.loads(data)


def neighbors(path):
    return json.loads(subprocess.check_output(['node','controls.mjs',str(path.resolve())],cwd=ROOT))


def check(folder,path,mode):
    assert mode in ('review','support')
    prompts=mode=='review'
    pack=payload(path,mode)
    if prompts: ranked=neighbors(path)['cases']
    names=NAMES if prompts else ('read',)
    events=read_run(folder/'events.jsonl')
    assert (folder/'health').read_text().strip()=='ok' and (folder/'status').read_text().strip()=='0'
    assert all(x['at']<=y['at'] for x,y in zip(events,events[1:]))
    monitors=read_run(folder/'monitor.jsonl')
    assert monitors and min(x['min'] for x in monitors)>32*GIB and max(x['peak'] for x in monitors)>0
    assert abs(events[0]['at']-monitors[0]['at'])<10000 and abs(events[-1]['at']-monitors[-1]['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(monitors,monitors[1:]))
    for x in events:
        if 'visits' in x:
            assert x['visits']==x['n']*48
            digest(x['routes'])
        if 'peak' in x:
            assert 0<=x['live']<=x['peak']<=13*GIB and x['avail']>32*GIB and x['gtt']>12*GIB
    stream=iter(e for e in events if e['event']!='progress')

    def take(kind,**kw):
        e=next(stream,None)
        assert e and e['event']==kind,(kind,e and e['event'])
        for k,v in kw.items():
            assert e[k]==v,(kind,k,v,e[k])
        return e

    inp=REVIEW if prompts else SUPPORT
    seq=take('setup',model=MODEL,sequence='0' if prompts else '1',streamed=False,source=WORKER,
             backend='amd',input=inp)
    take('loaded',bank=BANK,staged=7835222016,resident=7835222016)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    take('pipeline')
    take('index',mode=mode,len=len(pack['demos']))
    memos={}

    def memo(name):
        extra=pack['roles'][name] if name!='chat' else []
        ids=pack['chat']+extra
        stamp=key([['private',name],inp,MODEL,seq['bankID'],key(ids)])
        m=take('memo',name=name,n=len(extra) or 3000,length=len(ids),ticket=stamp,
               history=4096*(40*1024+8*len(ids)))
        digest(m['signature'])
        assert m['bytes']>=m['history'] and m['prefill']>0 and m['snapshot']>0
        memos[name]=m

    def recall(phase):
        r=take('recall',phase=phase,arm='chat')['report']
        return [(choice(f,q['options']),f['hash']) for f,q in zip(r,pack['recall'],strict=True)]

    memo('chat')
    original=recall('old')
    if prompts:
        memo('plain')
        memo('fixed')
    calls={}
    attempt=offset=0
    count=len(pack['cases'])
    stream_data=(folder/'samples.f32').read_bytes()
    rows=[None]*count

    def request(i,arm,rank,repeat=False):
        nonlocal attempt,offset
        attempt+=1
        k='a'+str(attempt)
        q=pack['cases'][i]
        ctx=dict(arm=arm,i=i,rank=rank,repeat=repeat)
        sample=arm in ('read','suffix')
        prompt='chat' if sample else 'plain' if arm=='retrieve' else arm
        idx=ranked[i]['neighbors'][:4] if arm=='retrieve' else pack['fixed'] if arm=='fixed' else []
        n=len(q['ids'])
        if prompts:
            n+=sum(map(len,pack['grammar']['parts']))+3
            if arm=='retrieve':n+=sum(len(pack['demos'][j]['ids']) for j in idx)
            if arm=='suffix':n+=len(pack['suffix'])
        e=take('review',**ctx,entry=key(q),prefix=memos[prompt]['ticket'],chosen=idx,n=n)
        assert 0<=e['load']<=e['wall'] and e['retrieve']>=0 and e['record']>=0
        if sample:
            data=stream_data[offset:offset+SAMPLES]
            assert len(data)==SAMPLES and e['offset']==offset and sha256(data).hexdigest()==e['h']
            offset+=SAMPLES
            if not repeat:rows[i]=data
            else:assert data==rows[i]
        else:assert e['h'] is None and e['offset'] is None and e['read']==e['copy']==e['record']==0
        assert len(e['fields'])==(4 if prompts else 0)
        e['answers']=''.join(choice(f,['0','1']) for f in e['fields'])
        take('observed',status='completed',attemptId=k,participantId='local-owner',threadId='private-review',
             adapterIdentities=[],modelIdentity='sha256:'+MODEL,error=None)
        e['settled']=take('settled',attemptId=k,context=ctx)['wall']
        assert e['settled']>=e['wall']
        if not repeat:
            assert (i,arm) not in calls
            calls[i,arm]=e
        else:assert calls[i,arm]['fields']==e['fields']

    indexes=order(count,16031,mode)
    for rank,i in enumerate(indexes):
        for j in order(len(names),16032,mode,rank):
            request(i,names[j],rank)
    for a in names:request(indexes[0],a,0,True)
    assert len(calls)==len(names)*count and all(rows)
    assert recall('restored')==original
    assert len(stream_data)==offset==(count+1)*SAMPLES
    take('restored',history=memos['chat']['signature'],bytes=offset,samples=count+1)
    take('closed',opens=1,closes=1,attempts=attempt,seen=attempt)
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    take('complete')
    assert next(stream,None) is None
    return calls,memos,b''.join(rows),events


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    calls,memos,samples,events=check(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
    print(len(calls),len(memos),len(samples),sha256(samples).hexdigest())
