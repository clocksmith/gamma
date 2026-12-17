"""Recount unedited GPU forwards and identify the exact readout captured per decision."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from prepare_worker import REF, payload

sys.path.insert(0,str(REF))
from replay import GIB, BANK, MODEL, SAMPLES, digest, choice, read_run, key, order

WORKER='4a65fcb27d113894265f7a6011daab0a0a7ac7930bd6ff81c237e81be9de8546'
BANK_BYTES=7835222016


def check(folder,mode):
    assert mode in ('support','review')
    body=payload(mode)
    inp=sha256(body).hexdigest()
    data=json.loads(body)
    n=len(data['cases'])
    assert n==(112 if mode=='support' else 64)
    for name,value in [('health','ok'),('status','0')]:
        assert (folder/name).read_text().strip()==value
    events=read_run(folder/'events.jsonl')
    health=read_run(folder/'monitor.jsonl')
    assert all(x['at']<=y['at'] for x,y in zip(events,events[1:]))
    assert all(0<b['at']-a['at']<15000 for a,b in zip(health,health[1:]))
    assert min(h['min'] for h in health)>32*GIB and max(h['peak'] for h in health)>0
    assert all(abs(health[j]['at']-events[j]['at'])<15000 for j in [0,-1])
    for e in events:
        if 'visits' in e:
            assert e['visits']==48*e['n']
            digest(e['routes'])
        if 'peak' in e:
            assert 0<=e['live']<=e['peak']<=13*GIB and e['avail']>32*GIB and e['gtt']>12*GIB
    stream=iter(x for x in events if x['event']!='progress')
    def take(kind,**values):
        e=next(stream,None)
        assert e and e['event']==kind,(kind,e and e['event'])
        for k,v in values.items():assert e[k]==v,(kind,k,v,e[k])
        return e
    seq=take('setup',model=MODEL,sequence='1' if mode=='support' else '0',
        streamed=False,input=inp,source=WORKER,backend='amd')
    take('loaded',bank=BANK,resident=BANK_BYTES,staged=BANK_BYTES)
    take('audit',phase='before',digest=BANK,bytes=BANK_BYTES)
    boot=take('pipeline')
    catalog=json.loads((REF/'receipts/scores.json').read_bytes())['review']['prefixes']
    def saved(name,ids,extra):
        return take('saved',name=name,n=extra,history=catalog[name],
          ticket=key([['private',name],inp,MODEL,seq['bankID'],key(ids)]))
    def recall(phase):
        r=take('recall',phase=phase,arm='chat')['report']
        return [(choice(f,q['options']),f['hash']) for f,q in zip(r,data['recall'],strict=True)]
    root=saved('chat',data['chat'],3000)
    initial=recall('old')
    assert [f[0] for f in initial]==['unit','local']
    role=saved('fixed',data['chat']+data['prefix'],1072)
    raw=(folder/'samples.f32').read_bytes()
    size=SAMPLES*4
    assert len(raw)==(n+1)*size
    reference={}
    if mode=='review':
        reference={e['i']:e['fields'] for e in read_run(REF/'receipts/preview/events.jsonl')
            if e['event']=='review' and e['arm']=='fixed' and not e['repeat']}
        assert len(reference)==n
    idx=order(n,16171,mode)
    outcomes=[None]*n
    samples=[None]*n
    for j,i in enumerate(idx+idx[:1]):
        q=data['cases'][i]
        context=dict(rank=j%n,i=i,repeat=j==n)
        a='a'+str(j+1)
        row=take('observedStates',**context,offset=j*size,entry=key(q),prefix=role['ticket'])
        piece=raw[j*size:(j+1)*size]
        assert sha256(piece).hexdigest()==row['tag']
        used=len(q['ids'])
        last=row['load']
        for k,(span,part,f) in enumerate(zip(row['spans'],data['grammar']['parts'],row['fields'],strict=True)):
            used+=len(part)+int(k>0)
            assert span['n']==used and 0<span['copy']<=span['ms']-last
            last=span['ms']
            choice(f,['0','1'])
        assert used==row['n'] and len(row['fields'])==4 and last<=row['wall']
        if reference:assert row['fields']==reference[i],i
        take('observed',status='completed',attemptId=a,threadId='draft-states',
             participantId='local-owner',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        end=take('settled',attemptId=a,context=context)
        assert row['wall']<=end['wall']
        row['settled']=end['wall']
        if j<n:outcomes[i],samples[i]=row,piece
        else:assert outcomes[i]['fields']==row['fields'] and samples[i]==piece
    assert initial==recall('restored')
    close=take('restored',history=root['history'],count=n+1)
    take('closed',attempts=n+1,opens=1,closes=1,seen=n+1)
    take('audit',phase='after',digest=BANK,bytes=BANK_BYTES)
    end=take('complete')
    assert next(stream,None) is None
    acquisition=dict(setup=boot['elapsed'],chat=root['ms'],role=role['ms'],recovery=close['ms'],
          settled=sum(x['settled'] for x in outcomes),elapsed=end['elapsed'],upload=sum(x['upload'] for x in outcomes),
          snapshots=root['bytes']+role['bytes'],sample_bytes=len(raw),samples_sha256=sha256(raw).hexdigest(),
          peak_device=max(e.get('peak',0) for e in events),rss=max(e.get('rss',0) for e in events),
          provider_active=sum(e['before']!=e['after'] for e in outcomes))
    return outcomes,b''.join(samples),acquisition


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    print(json.dumps(check(Path(sys.argv[1]),sys.argv[2])[2],indent=2,sort_keys=True))
