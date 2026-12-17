"""Require every prediction, activation, score and committed history to match the physical direct worker."""
from pathlib import Path
import argparse
import json
from math import ceil, isfinite
from statistics import median
from zipfile import ZipFile
import sys
from forecast import forecast,TOKEN_BYTES,CONV

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from chronology import digest,packed
from records import check as checked
GIB=2**30
EXTRA={'budget','oneReady','dropped','unlinked'}


def metric(rows):
    s=sorted(rows)
    assert s and all(isfinite(t) and t>=0 for t in s)
    return dict(n=len(s),total=sum(s),median=median(s),p95=s[ceil(.95*len(s))-1],maximum=s[-1])


def trace(events,old,build):
    def same(a,b,fields):
        for k in fields.split():assert a[k]==b[k],(a.get('event','member'),a.get('i'),k)
    def filter_log(seq):
        return [x for x in seq if x['event'] not in EXTRA|{'progress'}]
    assert [x['event'] for x in events if x['event'] in EXTRA]==['budget','oneReady','dropped','unlinked']
    assert events[0]['source']==build and events[-1]['event']=='complete'
    assert not events[0]['streamed'] and events[0]['backend']=='amd'
    assert events[0]['limit']==13*GIB+7835222016 and events[0]['maxBinding']>=679477248
    req={
        'setup':'sequence model input bankID backend arch streamed limit',
        'loaded':'bank staged resident','audit':'phase digest bytes',
        'root':'n bytes history ticket routes','role':'n bytes history ticket routes',
        'recall':'report phase arm','predicted':'i repeat job digest prefix prefixSize fields n tag routes offset',
        'observed':'id participantId threadId attemptId modelIdentity adapterIdentities status error',
        'settled':'attemptId context','feedback':'i repeat label changed lesson library',
        'checkpoint':'i history','repeated':'n count','catalog':'kind digest bytes jobs',
        'reimport':'job n count ticket history routes','restored':'count history',
        'closed':'opens closes attempts seen','released':'retained','pipeline':'','complete':'',
    }
    for a,b in zip(filter_log(events),filter_log(old),strict=True):
        assert a['event']==b['event']
        same(a,b,req[a['event']])
        if a['event']=='predicted':
            same(a['proposed']['small'],b['proposed']['small'],'base prediction scores steps bytes checksums')
            assert [v['n'] for v in a['spans']]==[v['n'] for v in b['spans']]
        if a['event']=='feedback':
            same(a['results']['small'],b['results']['small'],'after size')
            if b['stored'] is None:assert a['stored'] is None
            else:same(a['stored'],b['stored'],'prior next bytes signature n visits routes')
        if a['event']=='checkpoint':same(a['written'],b['written'],'count bytes')
        if 'visits' in b:same(a,b,'visits upload')
    for e in events:
        if 'peak' in e:
            assert 0<=e['live']<=e['peak']<=events[0]['limit']
            assert e['avail']>32*GIB and e['gtt']>12*GIB
        if 'visits' in e:assert e['upload']==0 and e['visits']==48*e['n']
        if e.get('stored'):assert e['stored']['upload']==0
    assert all(x['at']<=y['at'] for x,y in zip(events,events[1:]))


def audit(run,reference,signature,private=False):
    checked(run)
    with ZipFile(reference) as z:
        old=list(map(json.loads,z.read('events.jsonl').splitlines()))
        original=json.loads(z.read('audit.json'))
        assert digest(z.read('events.jsonl'))+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        assert z.read('status').strip()==b'0' and z.read('health').strip()==b'ok'
    rows=list(map(json.loads,(run/'events.jsonl').read_bytes().splitlines()))
    mon=list(map(json.loads,(run/'monitor.jsonl').read_bytes().splitlines()))
    assert min(x['min'] for x in mon)>32*GIB and max(x['peak'] for x in mon)>0
    assert all(0<b['at']-a['at']<15000 for a,b in zip(mon,mon[1:]))
    assert abs(mon[0]['at']-rows[0]['at'])<12000 and abs(mon[-1]['at']-rows[-1]['at'])<16000
    lookup={k:h for h,k in (s.split('  ') for s in signature.read_text().splitlines())}
    trace(rows,old,lookup['worker/doppler/closure.sha256'])
    assert lookup['inputs.json']==rows[0]['input']
    def find(k):return [x for x in rows if x['event']==k]
    def one(k):
        x,=find(k)
        return x
    common=one('root')['bytes']+one('role')['n']*TOKEN_BYTES+CONV
    start=one('root')['n']+one('role')['n']
    entries=original['entries']
    quick=entries==2
    assert entries in (2,20)
    trained=4 if quick else 320
    repeats=2 if quick else 20
    attempts=8 if quick else 500
    assert original['attempts']==attempts
    previous={}
    saved={}
    approved={}
    charged={}
    labels={}
    loads=[]
    deadlines={}
    switch=[]
    read=0
    filesz=0
    segments=0
    responses=[]
    teach=[]
    activity=0
    samples=(run/'samples.f32').read_bytes() if private else None
    if private:assert len(samples)==attempts*110592==original['original_samples_bytes']
    for h,(x,s,f) in enumerate(zip(find('predicted'),find('settled'),find('feedback'),strict=True)):
        j=x['job']
        n=previous.get(j,0)
        assert x['prefixSize']==n+start
        assert x['at']<=s['at']<=f['at'] and 0<x['load']<=x['wall']<=s['wall']
        if private:
            assert digest(samples[h*110592:(h+1)*110592])==x['tag']
        z=f['files']
        assert f['host']==common
        if n:
            read+=n*TOKEN_BYTES+CONV
            loads.append(x['load'])
        if h<trained:
            assert f['label'] is not None
            delta=x['spans'][0]['n']+f['stored']['n']
            previous[j]=n+delta
            charged[j]=charged.get(j,0)+s['wall']+f['elapsed']
            deadlines[j]=deadlines.get(j,0)+x['spans'][0]['archive']+x['proposed']['small']['full']+f['elapsed']
            labels[j]=labels.get(j,0)+1
            saved[j]=f['stored']['signature']
            approved[j]=f['lesson']['digest'],f['results']['small']['after']
            assert f['stored']['append']==dict(n=start+n+delta,rows=delta*TOKEN_BYTES,
                bytes=delta*TOKEN_BYTES+CONV,segments=labels[j],signature=saved[j])
            filesz+=delta*TOKEN_BYTES+CONV
            segments+=1
            teach.append(f['elapsed'])
        elif h<attempts-repeats:
            assert not x['repeat'] and f['label'] is None
            responses.append(s['wall']+f['elapsed'])
            switch.append(x['load'])
        else:assert x['repeat'] and f['label'] is None
        assert z['reads']==len(loads) and z['read']==read and z['files']==len(previous)
        assert z['writes']==z['segments']==segments and z['written']==z['resident']==filesz
        assert z['idBytes']==sum(previous.values())*4
        activity+=int(x['before']!=x['after'])
    assert len(responses)==original['late'] and len(previous)==entries and h+1==attempts
    if private:
        for j,(example,corrections) in approved.items():
            assert digest((run/(j+'.local')).read_bytes())==example
            for i,a in enumerate(corrections):assert digest((run/'catalog'/f'{j}-{i}-small.bin').read_bytes())==a
    if not quick:
        forecasted=forecast(reference)
        assert forecasted['total_read']==read and forecasted['total_write']==filesz
    checkpoint=one('checkpoint')['pages']['retained']
    assert checkpoint['slots']==2 and checkpoint['image']==common
    live=one('oneReady')
    first=min(previous)
    assert live['job']==first and live['history']==saved[first]
    assert live['pages']['retained']['slots']==3
    counts=live['files']
    assert counts['files']==entries and counts['read']==read+previous[first]*TOKEN_BYTES+CONV
    assert counts['reads']==len(loads)+1
    dropped=one('dropped')
    assert dropped['job']==first and dropped['files']['files']==entries-1
    assert dropped['files']['resident']==filesz-previous[first]*TOKEN_BYTES-labels[first]*CONV
    finished=one('unlinked')
    assert all(finished['files'][k]==0 for k in ('scratch','resident','idBytes','files','segments'))
    free=one('released')
    assert free['retained']['bufferBytes']==free['retained']['slots']==0
    # One reusable read buffer can also be part of views. Count it once at the
    # boundary and give a conservative peak envelope that may double-count it.
    working=checkpoint['bufferBytes']+counts['scratch']+counts['idBytes']
    bound=free['peaks']['bufferBytes']+counts['scratch']+counts['peakWriteScratch']+counts['peakIdBytes']
    io={k:finished['io'][k]-one('budget')['io'][k] for k in ('physicalRead','physicalWrite')}
    assert min(io.values())>=0
    return dict(attempts=attempts,feedback=trained,reference=digest(reference.read_bytes()),
        source=rows[0]['source'],inputs=rows[0]['input'],history=one('restored')['history'],
        boundary=working,upper=bound,live_images=free['peaks'],limits=counts,
        rough_io=io,cache_system=[x['io']['cached'] for x in [one('budget'),live,finished]],
        tracked_gpu=max(v.get('peak',0) for v in rows),rss=max(v.get('rss',0) for v in rows),
        min_available=min(m['min'] for m in mon),largest_extra=max(deadlines.values()),all_feedback_ms=sum(charged.values()),
        feedback_writes=metric(teach),later=metric(responses),later_load=metric(switch),provider_activity=activity,
        original=original['after_learning']['bufferBytes'],original_later=original['request']['ms'],
        original_cold=original['cold']['ms'],warm=one('oneReady')['pages']['retained'],
        recovery_ms=one('restored')['ms'],cold_ms=one('reimport')['ms'],repeat_ms=one('repeated')['ms'],
        total_ms=one('complete')['elapsed'],original_ms=original['elapsed'],original_scores=original.get('scores'))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('run',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--private',action='store_true')
    p.add_argument('--small',action='store_true')
    a=p.parse_args()
    r=ROOT/'resident'/('direct-practice.zip' if a.small else 'direct-history.zip')
    out=audit(a.run,r,HERE/('smoke.sha256' if a.small else 'cache.sha256'),a.private)
    with a.out.open('xb') as stream:stream.write(packed(out))
    print(out['attempts'],out['boundary'],out['upper'],out['total_ms'],out['later'])
