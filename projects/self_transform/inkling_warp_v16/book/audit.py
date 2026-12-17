"""Recheck every original answer, lesson revision, authorized branch, score and restoration."""
from pathlib import Path
from statistics import median
import json
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from records import check
from verify import CHAT, BANK, FILES, MODEL, GIB, key, parse, sha
from chronology import digest, packed


def test(run,quick,private):
    check(run)
    sequence=0 if quick else 2
    mode='smoke' if quick else 'cache'
    manifest=(HERE/(mode+'.sha256')).read_text().splitlines()
    assert manifest[1].split()[0]==FILES[sequence]
    source=manifest[2].split()[0]
    with ZipFile(ROOT/'resident'/('direct-practice.zip' if quick else 'direct-history.zip')) as z:
        raw=z.read('events.jsonl')
        assert digest(raw)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        ref=list(map(json.loads,raw.splitlines()))
    assert ref[0]['input']==FILES[sequence] and ref[-1]['event']=='complete'
    def original(ev):
        return [r for r in ref if r['event']==ev and not r.get('repeat')]
    replies=original('predicted')
    lessons=original('feedback')
    answers=len(replies)
    n=2 if quick else 20
    f=4 if quick else 320
    assert answers==len(lessons)==(6 if quick else 480)
    assert all(i==x['i']==y['i'] for i,(x,y) in enumerate(zip(replies,lessons)))
    names=sorted({x['job'] for x in replies})
    new={r['job']:r['i'] for r in replies[f:f+n]}
    old={r['job']:r['i'] for r in replies[f-n:f]}
    assert sorted(new)==names==sorted(old)
    tape=parse(run/'events.jsonl')
    mon=parse(run/'monitor.jsonl')
    assert min(x['min'] for x in mon)>32*GIB and max(x['peak'] for x in mon)>0
    assert abs(tape[0]['at']-mon[0]['at'])<10000 and abs(tape[-1]['at']-mon[-1]['at'])<15000
    assert all(0<b['at']-a['at']<15000 for a,b in zip(mon,mon[1:]))
    assert all(a['at']<=b['at'] for a,b in zip(tape,tape[1:]))
    for x in tape:
        if 'avail' in x:
            assert x['avail']>32*GIB and x['gtt']>12*GIB
    it=iter(r for r in tape if r['event']!='progress')
    def take(e,**keys):
        r=next(it)
        assert r['event']==e,(e,r['event'])
        for k,y in keys.items():
            assert r[k]==y,(e,k,str(r[k])[:190],str(y)[:190])
        return r
    take('setup',input=FILES[sequence],source=source,backend='amd',model=MODEL,sequence=str(sequence),
         bankID=ref[0]['bankID'],limit=13*GIB+7835222016)
    take('loaded',bank=BANK)
    take('audit',phase='before',digest=BANK,bytes=15670444032)
    boot=take('pipeline')
    root=take('root',history=CHAT,n=3000)
    facts=original('recall')[0]['report']
    assert [r['chosen'] for r in facts]==['unit','local']
    take('recall',phase='old',report=facts)
    role=take('role',history=original('role')[0]['history'])
    calls=[]
    revisions=[]
    learned=[]
    counts={}
    def version(i):
        a=lessons[i]
        v=a['results']['small']
        l=a['lesson']
        return dict(examples=l['n'],lesson=l['digest'],readers=v['after'],
                    approval=key([l['digest'],*v['after']]),bytes=l['bytes']+v['size'],
                    history=a['stored']['signature'])
    def ask(kind,ids):
        cancel=kind=='abort'
        if cancel:
            take('abort',indices=ids)
        k=str(1+len(calls))
        take('observed',attemptId='a'+k,threadId='corrections',participantId='local-owner',
             status='cancelled' if cancel else 'completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[])
        s=take('settled',attemptId='a'+k,context=dict(indices=ids,kind=kind))
        calls.append((kind,s['wall']))
        if cancel:return
        x=take('answer',indices=ids,kind=kind)
        assert len(x['results'])==len(ids)
        assert x['ms']>=s['wall']>0 and (sha(x['ticket']) if kind=='teach' else x['ticket'] is None)
        for idx,y in zip(ids,x['results'],strict=True):
            orig=replies[idx]
            r=orig['proposed']['small']
            assert y['job']==orig['job'] and y['samples']==orig['tag'],(idx,y['job'],'activation')
            assert y['base']==r['base'] and y['prediction']==r['prediction'] and y['scores']==r['scores']
            assert y['outputs']==[b['hash'] for b in orig['fields']],(idx,'logits')
            assert all(y['visits'][k]==orig[k] for k in ('routes','visits','upload','dispatchGroups'))
            prev=[i for i in range(min(idx,f)) if replies[i]['job']==orig['job']]
            assert y['version']==(version(prev[-1])['approval'] if prev else None)
        counts[kind]=counts.get(kind,0)+len(ids)
        return x
    def rev(job,op,previous,target):
        x=take('revision',job=job,op=op)
        assert x['ms']>=0
        for name,i in [('prior',previous),('result',target)]:
            w=x[name]
            expected=dict(examples=0,approval=None,bytes=0) if i is None else version(i)
            assert all(w[k]==v for k,v in expected.items())
        assert (x['result']['canRedo'],x['result']['canUndo'])==(op=='undo',op=='redo')
        revisions.append((op,x['ms']))
    ask('abort',[0,1])
    start=take('cancelled')
    assert start['retained']['slots']==2
    if quick:
        ask('teach',[0,1])
        tx=take('paired')
        assert [x['approval'] for x in tx['jobs']]==[version(i)['approval'] for i in range(2)]
        for i in range(2):
            rev(replies[i]['job'],'undo',i,None)
            rev(replies[i]['job'],'redo',None,i)
    take('restart',state=start['state'])
    scan={}
    for i in range(f):
        x=ask('teach',[i])
        j=replies[i]['job']
        y=take('learn',job=j,i=i,label=lessons[i]['label'])
        assert all(y['next'][k]==v for k,v in version(i).items())
        assert x['results'][0]['version']==scan.get(j)
        scan[j]=y['next']['approval']
        learned.append((j,x['ms'],y['ms']))
    take('recall',phase='learned',report=facts)
    saved=take('files',n=n)
    assert saved['storage']['versions']==2*n
    assert saved['storage']['activeBytes']==sum(version(i)['bytes'] for i in old.values())
    if private:
        for j in names:
            desired=version(old[j])
            for suffix,h in zip(['.local','-0.bin','-1.bin'],[desired['lesson'],*desired['readers']],strict=True):
                assert digest((run/'jobs'/(j+suffix)).read_bytes())==h
    later=[ask('apply',[i])['ms'] for i in range(f,answers)]
    marker=None
    together=[]
    for p in range(0,n,2):
        pair=names[p:p+2]
        ids=[new[j] for j in pair]
        together.append(ask('together',ids)['ms'])
        for pos,job in enumerate(pair):
            last=old[job]
            prior=next(i for i in reversed(range(last)) if replies[i]['job']==job)
            rev(job,'undo',last,prior)
            retry=list(ids)
            retry[pos]=last
            ask('changed',retry)
            rev(job,'redo',prior,last)
        ask('recovered',ids)
        stamp=take('checked',names=pair)['state']
        assert sha(stamp) and marker in (None,stamp)
        marker=stamp
    ask('cold',[new[names[0]]])
    returned=take('returned',job=names[0])
    assert all(returned['installed'][k]==v for k,v in version(old[names[0]]).items())
    take('recall',phase='restored',report=facts)
    restored=take('restored',history=CHAT)
    take('closed',opens=1,closes=1,attempts=len(calls),seen=len(calls))
    freed=take('released')
    assert freed['retained']['slots']==freed['retained']['bufferBytes']==0
    take('audit',phase='after',digest=BANK,bytes=15670444032)
    complete=take('complete')
    assert next(it,None) is None
    assert complete['peak']<=13*GIB+7835222016
    assert len(revisions)==2*n+4*int(quick)
    def times(values):
        return dict(n=len(values),total=sum(values),median=median(values),maximum=max(values))
    return dict(source=source,original=digest(raw),attempts=len(calls),matched=counts,questions=answers,
      jobs=n,teaching_ms=sum(x+y for j,x,y in learned),
      max_learning_job_ms=max(sum(x+y for j,x,y in learned if j==job)for job in names),
      feedback_ms=times([y for j,x,y in learned]),later_ms=times(later),together_ms=times(together),
      undo_ms=times([t for k,t in revisions if k=='undo']),redo_ms=times([t for k,t in revisions if k=='redo']),
      storage=saved['storage'],history=saved['pages']['retained'],peaks=freed['peaks'],disk_ms=saved['ms'],
      cold_ms=returned['ms'],restore_ms=restored['ms'],root_ms=root['ms'],role_ms=role['ms'],
      setup_ms=boot['elapsed'],total_ms=complete['elapsed'],gpu_peak=complete['peak'],
      rss=max(r.get('rss',0) for r in tape),activity=sum(r['before']!=r['after'] for r in tape if r['event']=='answer'),
      restarts=sum(r['event']=='restart' for r in tape))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    run,dst=map(Path,sys.argv[1:3])
    allowed=['--small','--private']
    assert all(t in allowed for t in sys.argv[3:])
    result=test(run,'--small' in sys.argv,'--private' in sys.argv)
    with dst.open('xb') as f:f.write(packed(result))
    print({k:result[k] for k in ('attempts','matched','jobs','storage','cold_ms','total_ms')})
