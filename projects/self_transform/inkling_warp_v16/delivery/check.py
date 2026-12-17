"""Recount transfer on the receiver. Compare device-local restoration and cross-device votes separately."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import math
import struct
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from verify import MODEL,BANK,GIB,sha,key,choice,parse
from chronology import order,digest,packed
from score import score,read
from records import check
from replicate import coded,vectors,estimate,header
sys.path.append(str(HERE.parent/'branch'))
from branch.check import moments,TRUTH,lesson
from branch.package import short,INPUT
from delivery.build import bundle


def source_rows(source_zip):
    with ZipFile(source_zip) as f:
        source=[json.loads(t) for t in f.read('events.jsonl').splitlines()]
        total=json.loads(f.read('audit.json'))
    assert source[0]['backend']=='amd' and source[-1]['event']=='complete'
    return source,total


def unpack(file,stamp,job,p,expected):
    raw=file.read_bytes()
    assert digest(raw)==stamp['digest'] and len(raw)==stamp['bytes']
    sizes=struct.unpack_from('<III',raw,8)
    i=52;pieces=[]
    for n in sizes:
        pieces.append(raw[i:i+n]);i+=n
    assert bundle(p,job,pieces)==(raw,stamp)
    assert pieces[0]==lesson(p,job,expected)
    for k,item in enumerate(pieces[1:]):
        n=len(expected)
        assert len(item)==144+456*n and digest(item[:-32])==item[-32:].hex()
        h=bytearray(header('small',p['profile'],p['jobs'][job],k))
        struct.pack_into('<H',h,6,n)
        assert item[:112]==h
        assert all(int(x[1][k])==struct.unpack_from('<I',item,112+456*t)[0] for t,x in enumerate(expected))
    return [b[:-32] for b in pieces[1:]]


def replay(run,packet,pins,source_zip,truth=None,private=False):
    check(run)
    p=read(packet)
    trial=p['mode']=='smoke'
    stream=HERE.parent/'receipts/queues/cache.json'
    assert digest(stream.read_bytes())==INPUT
    raw=short(stream.read_bytes()) if trial else stream.read_bytes()
    old=json.loads(raw)
    begin=len(old['feedback'])
    assert all(p[k]==old[k] for k in ['role','profile','chat','recall','grammar'])
    assert 'feedback' not in p
    assert p['cases']==[{k:q[k] for k in ['job','text','message']} for q in old['cases'][begin:]]
    jobs=2 if trial else 20
    total=2 if trial else 160
    attempts=total+jobs
    assert len(p['cases'])==total and p['rounds']*jobs==begin
    assert len(p['approval'])==jobs and len(p['chat'])==3000
    stamp={k:h for h,k in (r.split('  ') for r in pins.read_text().splitlines())}
    pin=stamp['inputs.json']
    assert digest(packet.read_bytes())==pin
    source,prior=source_rows(source_zip)
    assert source[0]['input']==digest(raw) and prior['attempts']==(8 if trial else 500)
    prev=[e for e in source if e['event']=='predicted' and not e['repeat']][begin:]
    assert len(prev)==total
    final={e['lesson']['job']:e for e in source if e['event']=='feedback' and e.get('lesson')}
    arrays={}; steps={}; g=p['grammar']; checks=[]
    for j,record in p['approval'].items():
        assert p['jobs'][j]==old['jobs'][j] and p['headers'][j]==old['headers'][j]
        rows=[(q['message'],f) for q,f in zip(old['cases'][:begin],old['feedback'],strict=True) if q['job']==j]
        assert len(rows)==p['rounds']
        e=final[j]
        assert record['parts']==[e['lesson']['digest'],*e['results']['small']['after']]
        arrays[j]=unpack(packet.parent/'worker/doppler/skills'/(j+'.skill'),record,j,p,rows)
        checks.append([p['jobs'][j],*record['parts'][1:]])
        ids=list(p['headers'][j])
        for message,s in rows:
            for part in (message,g['parts'][0],[g['tokens'][s[0]]],g['parts'][1],[g['tokens'][s[1]]],g['end']):
                ids.extend(part)
        steps[j]=ids
    events=parse(run/'events.jsonl');mon=parse(run/'monitor.jsonl')
    assert all(x['at']<=y['at'] for x,y in zip(events,events[1:]))
    assert max(t['peak'] for t in mon)>0 and min(t['min'] for t in mon)>3.5*GIB
    assert abs(mon[0]['at']-events[0]['at'])<10000 and abs(mon[-1]['at']-events[-1]['at'])<15000
    assert all(0<b['at']-a['at']<15000 for a,b in zip(mon,mon[1:]))
    for e in events:
        if 'peak' in e:assert e['avail']>3.5*GIB and 0<=e['live']<=e['peak']<=13*GIB
        if 'visits' in e:assert sha(e['routes']) and e['visits']==48*e['n']
    stream=iter(e for e in events if e['event']!='progress')
    def take(k,**kw):
        e=next(stream)
        assert e['event']==k,(k,e['event'])
        for x,v in kw.items():assert e[x]==v,(k,x,e[x],v)
        return e
    setup=take('setup',input=pin,source=stamp['worker/doppler/closure.sha256'],backend='nvidia',
        streamed=True,sequence='0' if trial else '1',model=MODEL)
    def ticket(w,ids):
        return key([['job',w],pin,MODEL,setup['bankID'],key(ids)])
    take('loaded',bank=BANK,resident=7835222016,staged=7835222016)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    boot=take('pipeline')
    root=take('root',n=3000,ticket=ticket('chat',p['chat']),bytes=269910016)
    assert sha(root['history'])
    probes=take('recall',arm='chat',phase='old')['report']
    assert [choice(x,q['options']) for x,q in zip(probes,p['recall'],strict=True)]==['unit','local']
    common=p['chat']+p['role']
    role=take('role',n=len(p['role']),ticket=ticket('role',common),bytes=271941632)
    assert sha(role['history'])
    replies=[];loads={};cold=[];warm=[];repeat=[];count=0;delta=0.;diverge=[]
    samples=(run/'samples.f32').read_bytes() if private else None
    if private:assert len(samples)==110592*attempts
    ids=[*range(total),*range(jobs)]
    for k,i in enumerate(ids):
        q=p['cases'][i];j=q['job'];a=p['approval'][j];new=j not in loads;again=k>=total
        assert new==(k<jobs)
        if new:
            count+=sum(len(r)+32 for r in arrays[j])
            loads[j]=take('installed',job=j,bytes=a['bytes'],lesson=a['digest'],n=len(steps[j]),
                 count=p['rounds'],ticket=ticket('feedback',common+steps[j]),files=count)
            assert sha(loads[j]['history']) and loads[j]['pages']['slots']==3+k
        n=len(q['message'])+sum(map(len,g['parts']))+1
        rec=take('answer',i=i,source=key(q),repeat=again,job=j,cold=new,n=n,prefix=loads[j]['ticket'])
        assert sha(rec['tag']) and rec['order']==rec['routes']
        fields=rec['fields'];vote=rec['vote']
        assert vote['base']==''.join(choice(x,['0','1']) for x in fields)
        assert len(fields)==2 and vote['checksums']==a['parts'][1:] and vote['steps']==p['rounds']
        assert vote['bytes']==sum(len(r)+32 for r in arrays[j])
        assert len(vote['scores'])==2 and all(math.isfinite(x) for x in vote['scores'])
        assert vote['prediction']==''.join(str(int(x>0)) for x in vote['scores'])
        if private:
            buf=samples[k*110592:(k+1)*110592]
            assert digest(buf)==rec['tag']
            z=coded(vectors(np.frombuffer(buf,dtype='<f4')),'small')
            for l,x in enumerate(fields):
                u,v=x['scores']
                score_=estimate(arrays[j][l],v-u,z[l])
                delta=max(delta,abs(score_-vote['scores'][l]))
                assert delta<1e-8 and (score_>0)==bool(int(vote['prediction'][l]))
        aid='a'+str(k+1)
        take('observed',attemptId=aid,status='completed',threadId='transferred',participantId='local-owner',
             modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        wall=take('settled',attemptId=aid,context={'i':i,'repeat':again})['wall']
        assert wall>=rec['ms']>rec['restore']>0
        (repeat if again else cold if new else warm).append(wall)
        if again:
            for atom in ['fields','tag','vote','order','prefix']:
                assert rec[atom]==replies[i][atom],(i,atom)
        else:
            replies.append(rec)
            ref=prev[i]['proposed']['small']
            if any(vote[f]!=ref[f] for f in ['base','prediction']):
                diverge.append(dict(i=i,job=j,source=[ref['base'],ref['prediction']],peer=[vote['base'],vote['prediction']]))
    kept=take('repeated',count=jobs,files=count,approval=key(sorted(checks)))
    take('recall',arm='chat',phase='restored',report=probes)
    restored=take('restored',history=root['history'])
    take('closed',attempts=attempts,seen=attempts,opens=1,closes=1)
    assert take('released')['retained']['bufferBytes']==0
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    end=take('complete')
    assert next(stream,None) is None
    out=dict(jobs=jobs,attempts=attempts,practice=trial,provider=setup['description'],history=root['history'],
        payload=sum(x['bytes'] for x in p['approval'].values()),allowlist=len(packed(p['approval'])),
        provider_facts=2,changes=diverge,elapsed=end['elapsed'],original=prior['elapsed'],
        prepare=boot['elapsed'],root=root['ms'],role=role['ms'],startup=moments(cold),again=moments(repeat),
        warm=moments(warm) if warm else None,restore=restored['ms'],installed=kept['pages'],
        build=moments([e['ms'] for e in loads.values()]),peak_device=max(x.get('peak',0) for x in events),
        peak_rss=max(x.get('rss',0) for x in events),lowest=min(x['min'] for x in mon),
        upload=sum(x.get('upload',0) for x in events),base_equal=sum(x['vote']['base']==y['proposed']['small']['base'] for x,y in zip(replies,prev,strict=True)),
        corrected_equal=sum(x['vote']['prediction']==y['proposed']['small']['prediction'] for x,y in zip(replies,prev,strict=True)),
        corrector=moments([x['readout'] for x in replies]),alone=moments([x['alone'] for x in replies]))
    if truth:
        assert not trial and digest(truth.read_bytes())==TRUTH
        results={}
        for arm,label in [('examples','base'),('adjusted','prediction')]:
            d={name:'00' for _,_,name in order()[:320]}
            for x,(_,j,name) in zip(replies,order()[320:],strict=True):
                assert j==x['job']
                d[name]=x['vote'][label]
            results[arm]=d
        out['scores']=score(read(truth),results)['arms']
    if private:print('Recomputed',2*attempts,'scores, max error',delta)
    return out


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    for k in ['run','packet','pins','source','dest']:p.add_argument(k,type=Path)
    p.add_argument('--truth',type=Path)
    p.add_argument('--private',action='store_true')
    args=p.parse_args()
    result=replay(args.run,args.packet,args.pins,args.source,args.truth,args.private)
    print({k:result[k] for k in ['attempts','base_equal','corrected_equal','payload','elapsed','startup','warm']})
    with args.dest.open('xb') as f:f.write(packed(result))
