"""Independently compare the client timeline with the GPU receipts. No grading key."""
from base64 import b64decode
import json
from math import isfinite
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import digest,packed
from verify import CHAT,MODEL,BANK,GIB,parse,sha
from records import check

TEACH="""open ask status teach !ask !confirm cancel status teach !confirm !confirm confirm !confirm
ask status undo ask status redo ask teach confirm status undo ask teach confirm status !redo
ask ask ask ask ask save forget !ask ask enable !load !load load ask !ask status close"""
RELOAD="open !load !load load ask ask ask forget !ask close"


def review(r,receipt,prior=None):
    check(r)
    tape=parse(r/'events.jsonl')
    rows=(r/'checks.sha256').read_text().splitlines()
    raw=receipt.read_bytes()
    assert digest(raw)+'  receipt.json' in rows
    client=json.loads(raw)
    lines=client['timeline']
    fresh=prior is None
    assert client['intent']==('trial' if fresh else 'reload')
    expect=(TEACH if fresh else RELOAD).split()
    assert [x['op'] if x['ok'] else '!'+x['op'] for x in lines]==expect
    assert all(k not in x for x in lines for k in ['data','ticket','text'])
    result=client['result']
    packet=result['packet']
    b=b64decode(packet['data'],validate=True)
    assert len(b)==packet['bytes']<=40000 and digest(b)==packet['approval']
    assert result['original']==CHAT
    manifest=(HERE/'smoke.sha256').read_bytes()
    assert digest(manifest)==client['source']
    f={n:h for h,n in [line.split() for line in manifest.decode().splitlines()]}
    mon=parse(r/'monitor.jsonl')
    assert min(x['min'] for x in mon)>32*GIB and max(x['peak'] for x in mon)>0
    assert abs(tape[0]['at']-mon[0]['at'])<10000 and abs(tape[-1]['at']-mon[-1]['at'])<15000
    assert all(0<b['at']-a['at']<15000 for a,b in zip(mon,mon[1:]))
    assert all(a['at']<=b['at'] for a,b in zip(tape,tape[1:]))
    assert all(x['avail']>32*GIB and x['gtt']>12*GIB for x in tape if 'avail' in x)
    it=iter(x for x in tape if x['event']!='progress')
    def take(e,**values):
        x=next(it)
        assert x['event']==e,(x['event'],e)
        for k,v in values.items():assert x[k]==v,(e,k)
        return x
    take('setup',backend='amd',model=MODEL,input=f['inputs.json'],sequence='0',
         source=f['worker/doppler/closure.sha256'],limit=13*GIB+7835222016,
         bankID='185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847')
    take('loaded',bank=BANK)
    take('audit',phase='before',digest=BANK,bytes=15670444032)
    take('pipeline')
    root=take('root',history=CHAT,n=3000,visits=3000*48)
    orig=take('recall',phase='original')['report']
    assert [x['chosen'] for x in orig]==['unit','local']
    take('role',n=62,visits=62*48)
    def row(n):return lines[n-1]
    calls=0
    thread=CHAT
    positions=3000
    elapsed={}
    for n,x in enumerate(lines,1):
        ot=x['op']
        if ot in ['ask','teach'] and x['ok']:
            calls+=1
            k='a'+str(calls)
            take('observed',attemptId=k,threadId='personal',participantId='local-owner',
                 status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[])
            m=take('settled',attemptId=k,context=dict(sequence=n,teach=ot=='teach',jobs=len(x['votes']),keep=x['kept']))
            assert 0<m['wall']<=x['ms']
            for a in x['votes']:
                assert all(a[v] in ('00','01','10','11') for v in ('answer','examples','corrected'))
                assert sha(a['evidence']) and (a['version'] is None or sha(a['version']))
        assert bool(x.get('kept'))==(not fresh and n==6)
        if x.get('kept'):
            assert sha(x['thread']) and x['thread']!=CHAT and 3000<x['positions']<7900
            thread,positions=x['thread'],x['positions']
        assert x['n']==n and x['thread']==thread and x['positions']==positions
        assert isfinite(x['wall']) and x['wall']>=x['ms']>=0
        take('handled',n=n,thread=thread,positions=positions,ms=x['ms'],ok=x['ok'],op=ot if x['ok'] else 'invalid')
        elapsed.setdefault(expect[n-1],[]).append(x['wall'])
    assert result['final']==thread
    visible=take('recall',phase='visible')['report']
    assert [x['chosen'] for x in visible]==['unit','local']
    if fresh:assert visible==orig
    take('recall',phase='removed',report=visible)
    take('recall',phase='originalAgain',report=orig)
    take('recall',phase='recomputed',report=visible)
    take('verified',turns=int(not fresh),n=positions,original=CHAT,history=thread)
    take('closed',opens=1,closes=1,attempts=calls,seen=calls)
    released=take('released')
    for k in ['chat','lessons','rebuild']:assert not released[k]['retained']['bufferBytes']
    take('audit',phase='after',digest=BANK,bytes=15670444032)
    complete=take('complete')
    assert next(it,None) is None
    ref=result['reference']
    if fresh:
        assert row(1)['jobs']==['prints','copy']
        assert row(3)['jobs']==row(8)['jobs'] and row(4)['votes']==row(9)['votes']
        assert row(2)['votes']==row(17)['votes']
        assert row(15)['jobs'][1]==row(18)['jobs'][1]
        assert row(14)['votes']==row(20)['votes']==row(25)['votes']
        assert row(23)['jobs'][0]['approval']!=row(28)['jobs'][0]['approval']
        assert row(23)['jobs'][0]['history']!=row(28)['jobs'][0]['history']
        assert ref==row(30)['votes']==row(31)['votes'][1:]==row(43)['votes']
        assert row(31)['votes'][:1]==row(38)['votes']
        assert row(35)['approval']==packet['approval'] and row(35)['bytes']==len(b)
        for j,mask in enumerate(['10','01','11']):
            v=ref[0]
            want=''.join(v['corrected' if bit=='1' else 'examples'][i] for i,bit in enumerate(mask))
            assert row(32+j)['votes']==[dict(v,answer=want)]
    else:
        previous=json.loads(prior.read_bytes())
        assert previous['intent']=='trial' and previous['source']==client['source']
        assert row(1)['jobs']==['copy','prints']
        assert packet==previous['result']['packet']
        assert ref==previous['result']['reference']==row(5)['votes']==row(6)['votes']==row(7)['votes']
        assert result['comparison']==dict(thread=thread,match=True)
    def timing(v):
        return dict(n=len(v),median_ms=median(v),total_ms=sum(v))
    assert client['wall']>complete['elapsed'] and client['boot']>=root['ms']
    return dict(source=client['source'],receipt=digest(raw),lesson_bytes=len(b),approved=packet['approval'],
                response=ref,init_ms=client['boot'],total_ms=client['wall'],worker_ms=complete['elapsed'],
                schedule=calls,commands=len(lines),rejected=sum(not x['ok'] for x in lines),thread=thread,
                original=CHAT,tokens=positions,original_recall=orig,final_recall=visible,
                by_message={k:timing(v) for k,v in elapsed.items()},
                peak_device=max(x.get('peak',0) for x in tape),peak_process_sample=max(x.get('rss',0) for x in tape),
                histories={k:released[k] for k in ['chat','lessons','rebuild']})


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    folder,receipt,dest,*args=map(Path,sys.argv[1:])
    info=review(folder,receipt,*args)
    with dest.open('xb') as out:out.write(packed(info))
    print(info['commands'],'commands verified. Device calls',info['schedule'],'active tokens',info['tokens'])
