"""Independently rebuild each plain-text lesson from the exact greedy tokens."""
from pathlib import Path
from statistics import median
from tokenizers import Tokenizer
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import digest,packed
from inputs import TOKENIZER
from verify import key,sha,parse,GIB,MODEL,BANK,CHAT,choice

PIN=['9c8f6ff3d538f5e26bd1a18e2c2b0676a71496391b8657a9b1141b6ee22a2bb6',
     '6fc35f411f1293757e46f7c6356c6c4febd9f956c548e1b4095bbe8d64cbfe5c']
SOURCE='6699b4fbd087eeaf2f1d96196fd3fb51f29b28aeabe02df4c613a61915ff78ad'


def inspect(out,packet,file,original=True):
    pin=digest(packet.read_bytes())
    seq=PIN.index(pin)
    p=json.loads(packet.read_bytes())
    assert digest(file.read_bytes())==TOKENIZER
    tok=Tokenizer.from_file(str(file))
    assert (out/'status').read_text().strip()=='0' and (out/'health').read_text().strip()=='ok'
    mon=parse(out/'monitor.jsonl')
    logs=parse(out/'events.jsonl')
    assert min(x['min'] for x in mon)>32*GIB and max(x['peak'] for x in mon)>0
    assert abs(mon[0]['at']-logs[0]['at'])<10000 and abs(mon[-1]['at']-logs[-1]['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(mon,mon[1:]))
    assert all(y['at']>=x['at'] for x,y in zip(logs,logs[1:]))
    for r in logs:
        if 'peak' in r:assert 0<=r['live']<=r['peak']<=13*GIB and r['avail']>32*GIB and r['gtt']>12*GIB
    events=iter(e for e in logs if e['event']!='progress')
    def take(name,**fields):
        e=next(events)
        assert e['event']==name,(e['event'],name)
        for k,v in fields.items():assert e[k]==v,(name,k,e[k],v)
        return e
    setup=take('setup',source=SOURCE,input=pin,sequence=str(seq),model=MODEL,backend='amd',streamed=False)
    def ticket(label,ids):
        return key([label,pin,MODEL,setup['bankID'],key(ids)])
    def visit(row,n):
        assert row['n']==n and row['visits']==48*n and sha(row['routes'])
    def recall(k):
        report=take('recall',phase=k,arm='chat')['report']
        assert [choice(t,f['options']) for t,f in zip(report,p['recall'],strict=True)]==['unit','local']
        return report
    take('loaded',resident=7835222016,staged=7835222016,bank=BANK)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    boot=take('pipeline')
    root=take('root',history=CHAT,ticket=ticket(['job','chat'],p['chat']))
    visit(root,3000)
    before=recall('old')
    size=0
    card={}
    pins=[]
    timings={}
    truncations=0
    reads=0
    accepted=0
    calls=0
    active=0
    peak=0
    for i,q in enumerate(p['tasks']):
        j=q['job']
        assert j not in card
        r=take('learned',job=j,source=key(q))
        assert r['prefix']['ticket']==ticket(['teach',j],q['prefix'])
        assert sha(r['prefix']['history'])
        visit(r['prefix'],len(q['prefix']))
        peak=max(peak,r['prefix']['bytes']+root['bytes'])
        active+=r['before']!=r['after']
        words=[]
        reads+=len(q['prefix'])
        for idx,(entry,tail) in enumerate(zip(r['records'],q['tails'],strict=True)):
            assert entry['field']==idx
            seqids=entry['words']
            assert all(0<=t<200000 and type(t)==int and t not in p['endline'] for t in seqids)
            stop=entry['stop']
            if stop=='limit':
                assert len(seqids)==p['limit']
                truncations+=1
            else:assert stop in p['endline'] or 200000<=stop
            steps=len(seqids)+int(stop!='limit')
            assert 0<steps<=p['limit'] and len(entry['hashes'])==steps and all(map(sha,entry['hashes']))
            assert entry['load']>0 and entry['write']>0
            visit(entry,len(tail)+steps-1)
            words.append(seqids)
            reads+=len(tail)
            accepted+=len(seqids)
            calls+=steps
        assert len(words)==2
        original_form={'job':j,'model':'sha256:'+MODEL,'profile':p['profile'],'task':q['digest'],'words':words}
        b=(json.dumps(original_form,separators=(',',':'))+'\n').encode()
        if original:assert b==(out/(j+'.note')).read_bytes()
        assert digest(b)==r['signature'] and len(b)==r['bytes']<=1024
        pins.append(digest(b))
        size+=len(b)
        phrases=[]
        for ids in words:
            s=tok.decode(ids,skip_special_tokens=False)
            assert all(a not in s for a in ['<|','\n','\r'])
            phrases.append(s)
        card[j]=dict(signature=digest(b),conditions=phrases,tokens=words,bytes=len(b))
        aid='a'+str(i+1)
        take('observed',attemptId=aid,threadId='personal-guide',participantId='local-owner',
             status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        end=take('settled',attemptId=aid,context=dict(job=j))
        assert end['wall']>=r['elapsed']>0
        timings[j]=end['wall']
    n=20 if seq else 2
    assert len(pins)==len(card)==n
    assert recall('restored')==before
    restore=take('restored',count=n,digest=key(pins),history=CHAT)
    take('closed',attempts=n,seen=n,opens=1,closes=1)
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    complete=take('complete')
    assert next(events,None) is None
    missing=[j for j in card if any(not s.strip() for s in card[j]['conditions'])]
    return dict(input=pin,closure=SOURCE,advice=card,successful=len(card)-len(missing),missing=missing,
        teacher_ms=timings,total_ms=sum(timings.values()),median_ms=median(timings.values()),max_ms=max(timings.values()),
        late=[j for j,v in timings.items() if v>60000],capped=truncations,stored_bytes=size,teacher_tokens=reads,
        generated_tokens=accepted,greedy_predictions=calls,provider_overlap=active,root_ms=root['ms'],
        boot_ms=boot['elapsed'],recovered_ms=restore['ms'],elapsed_ms=complete['elapsed'],
        device_peak=max(x.get('peak',0) for x in logs),resident_samples_peak=max(x.get('rss',0) for x in logs),snapshot_peak=peak)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    report=inspect(*map(Path,sys.argv[1:4]),original='--public' not in sys.argv)
    with Path(sys.argv[4]).open('xb') as f:f.write(packed(report))
    print({k:v for k,v in report.items() if k not in ('teacher_ms','advice')})
