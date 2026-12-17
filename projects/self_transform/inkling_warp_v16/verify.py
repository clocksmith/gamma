"""Reject incomplete trajectories before any comparison. No targets required."""
import json
import math
from pathlib import Path
from hashlib import sha256
import sys

from chronology import digest, order
GIB=2**30
MODEL='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
BANK='28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673'
CHAT='03a8512ee6cf649c53c4b33fe10ac4008520184dd3d9b0d56793f42250597785'
CLOSURE='803bf4128358a9d88fcc44c42763e824dabbf0cf81248b399b6dc59f73259e82'
DIMS=dict(calibrate=0,output=2304,small=448,medium=1920,large=7936)
MODES=('smoke','plain','cache','retrieve')
FILES=('3c987143e2f18113256ebe10fe7ca4684e3af5f6a81d3321aea37de1a3fae2f0',
       'c2022d211cfa192dfed4480ebd0fbfd4f9de709da19e660f1d110c323687987e',
       '909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15',
       '62182c28b334b465711eff092ab1b56cf491c3274141f66f60218a40e30f5290')


def key(x):
    return digest(json.dumps(x,separators=(',',':'),ensure_ascii=False).encode())


def parse(file):
    return [json.loads(t) for t in file.read_bytes().splitlines()]


def sha(h):
    return isinstance(h,str) and len(h)==64 and len(bytes.fromhex(h))==32


def choice(obj,names):
    assert len(obj['scores'])==len(names)
    assert all(math.isfinite(v) for v in obj['scores']) and sha(obj['hash'])
    assert obj['chosen']==names[obj['scores'].index(max(obj['scores']))]
    return obj['chosen']


def verify(path, source, capture=True):
    expected=CLOSURE
    raw=source.read_bytes()
    pack=json.loads(raw)
    mode=pack['mode']
    seq=MODES.index(mode)
    if mode=="smoke":expected="ae83e745f0a4cf5d46d7a6e60f34ddcb84760d7a912bc4a61ceb27998fe39fd2"
    assert digest(raw)==FILES[seq]
    for name,value in [('status','0'),('health','ok')]:
        assert (path/name).read_text().strip()==value
    full=parse(path/'events.jsonl')
    monitor=parse(path/'monitor.jsonl')
    assert all(x['at']<=y['at'] for x,y in zip(full,full[1:]))
    assert all(0<y['at']-x['at']<15000 for x,y in zip(monitor,monitor[1:]))
    assert abs(full[0]['at']-monitor[0]['at'])<10000 and abs(full[-1]['at']-monitor[-1]['at'])<15000
    assert min(x['min'] for x in monitor)>32*GIB and max(x['peak'] for x in monitor)>0
    for e in full:
        if 'peak' in e:
            assert 0<=e['live']<=e['peak']<=13*GIB and e['avail']>32*GIB and e['gtt']>12*GIB
        if 'visits' in e:assert e['visits']==e['n']*48 and sha(e['routes'])
    events=iter(e for e in full if e['event']!='progress')
    def take(name,**expected_fields):
        v=next(events)
        assert name==v['event'],(name,v['event'])
        for field,match in expected_fields.items():assert v[field]==match,(name,field,match,v[field])
        return v
    setup=take('setup',sequence=str(seq),source=expected,input=digest(raw),backend='amd',model=MODEL,streamed=False)
    def ticket(name,ids):
        return key([['job',name],digest(raw),MODEL,setup['bankID'],key(ids)])
    take('loaded',bank=BANK,resident=7835222016,staged=7835222016)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    boot=take('pipeline')
    chat=pack['chat']
    root=take('root',n=3000,ticket=ticket('chat',chat),history=CHAT)
    def probe(phase):
        r=take('recall',phase=phase,arm='chat')['report']
        assert [choice(z,s['options']) for z,s in zip(r,pack['recall'],strict=True)]==['unit','local']
        return r
    original=probe('old')
    base=chat+pack['role']
    shared=take('role',n=len(pack['role']),ticket=ticket('role',base))
    assert sha(shared['history'])
    n=len(pack['cases'])
    learn=mode in ('plain','smoke')
    steps=2 if mode=='smoke' else 16
    repeat=2 if mode=='smoke' else 20
    cases=pack['cases']
    limit=steps*repeat
    assert len(pack['feedback'])==limit
    samples=(path/'samples.f32').read_bytes() if capture else None
    stride=2*55296
    if capture:assert len(samples)==stride*(n+repeat)
    rows=[];adapters={};counts={};cache={};prefix={}
    grammar=pack['grammar'];p1,p2=grammar['parts']
    token=grammar['tokens'];end=grammar['end']
    def demo(k):
        a,b=pack['feedback'][k]
        return cases[k]['message']+p1+[token[a]]+p2+[token[b]]+end
    for step,i in enumerate([*range(n),*range(limit,limit+repeat)]):
        again=step>=n
        case=cases[i]; job=case['job']
        before=counts.get(job,0)
        prior=cache.get(job,base)
        head=[] if job in cache else pack['headers'][job]
        hits=case['near'] if mode=='retrieve' else []
        assert all(0<=k<min(limit,i) and cases[k]['job']==job for k in hits)
        prompt=head+[t for k in hits for t in demo(k)]+case['message']+p1
        m=len(prompt)+len(p2)+1
        v=take('predicted',i=i,job=job,digest=key(case),repeat=again,offset=step*stride,
               prefix=prefix.get(job,shared['ticket']),prefixSize=len(prior),n=m)
        assert sha(v['tag'])
        if capture:assert digest(samples[step*stride:(step+1)*stride])==v['tag']
        assert len(v['fields'])==2 and [x['n'] for x in v['spans']]==[len(prompt),m]
        first=''.join(choice(x,['0','1']) for x in v['fields'])
        aft='a'+str(step+1)
        take('observed',attemptId=aft,threadId='user-feedback',participantId='local-owner',
             status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        settle=take('settled',context=dict(i=i,repeat=again),attemptId=aft)
        label=pack['feedback'][i] if i<limit else None
        z=take('feedback',i=i,label=label,repeat=again,changed=(first!=label if label is not None else None))
        assert 0<v['load']<=v['wall']<=settle['wall'] and z['elapsed']>=0
        if mode=='cache' and label is not None:
            seg=z['stored']
            cache[job]=prior+head+demo(i)
            prefix[job]=ticket('feedback',cache[job])
            assert seg['prior']==ticket('handoff',prior+prompt)
            assert seg['next']==prefix[job] and sha(seg['signature'])
            assert seg['n']==len(p2)+2+len(end) and seg['visits']==seg['n']*48
        else:assert z['stored'] is None
        assert set(v['proposed'])==set(z['results'])==(set(DIMS) if learn else set())
        for kind,p in v['proposed'].items():
            size=lambda k:2*(144+k*(8+DIMS[kind]))
            assert p['bytes']==size(before) and p['steps']==before and p['base']==first
            if before:assert p['checksums']==adapters[job,kind]
            assert all(math.isfinite(x) for x in p['scores']) and len(p['scores'])==2
            assert p['prediction']==''.join(str(int(x>0)) for x in p['scores'])
            if not before:assert p['prediction']==first
            update=z['results'][kind]
            assert update['size']==size(before+(label is not None))
            assert len(update['after'])==2 and all(sha(h) for h in update['after'])
            assert (update['after']==p['checksums'])==(label is None)
            adapters[job,kind]=update['after']
        counts[job]=before+(label is not None)
        if again:
            a=rows[i][0]
            for k in ['fields','tag','routes','prefix']:assert v[k]==a[k]
            for k,q in v['proposed'].items():assert q['scores']==a['proposed'][k]['scores']
        else:rows.append((v,settle,z))
        if step+1==limit:
            assert probe('after-learning')==original
            check=take('checkpoint',i=i,history=CHAT)
    assert len(counts)==repeat and all(c==steps for c in counts.values())
    corroborate=take('repeated',n=repeat,count=n+repeat)
    totals={}
    if learn:
        for kind in DIMS:
            state=sorted([[pack['jobs'][job],*adapters[job,kind]] for job in counts])
            total=repeat*2*(144+steps*(DIMS[kind]+8))
            totals[kind]=take('catalog',kind=kind,jobs=repeat,digest=key(state),bytes=total)
            if capture:
                for job in counts:
                    for j,h in enumerate(adapters[job,kind]):
                        assert digest((path/'catalog'/f'{job}-{j}-{kind}.bin').read_bytes())==h
    assert probe('restored')==original
    reset=take('restored',count=n+repeat,history=CHAT)
    take('closed',attempts=n+repeat,seen=n+repeat,opens=1,closes=1)
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    finish=take('complete')
    assert next(events,None) is None
    report=dict(mode=mode,questions=n*2,repeat=repeat,source=expected,elapsed=finish['elapsed'],
        thread_ms=root['ms'],role_ms=shared['ms'],boot_ms=boot['elapsed'],shared_bytes=root['bytes']+shared['bytes'],
        max_snapshot_bytes=reset['peakHost'],peak_device=max(r.get('peak',0) for r in full),
        sampled_rss=max(r.get('rss',0) for r in full),after_learning=check['ms'],recovery=reset['ms'],
        repeats_ms=corroborate['ms'],requests_ms=sum(r['wall'] for _,r,_ in rows),
        feedback_ms=sum(z['elapsed'] for _,_,z in rows),catalog=totals,provider_active=sum(
            r['before']!=r['after'] for r,_,_ in rows),observation_bytes=(n+repeat)*stride)
    return report,rows


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2]))[0],sort_keys=True))
