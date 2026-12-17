"""Verify events from a guarded paired-project session. Exclude all later answers."""
from pathlib import Path
from statistics import median
from collections import Counter,defaultdict
from zipfile import ZipFile
from math import isfinite
import argparse,json,os,subprocess,sys

from prepare import digest,unique,read,save
HERE=Path(__file__).resolve().parent
V16=HERE.parent.parent/'inkling_warp_v16'
if not V16.is_dir():V16=Path(os.environ['V15']).parent/'inkling_warp_v16'
sys.path.append(str(V16))
from records import check
from verify import CHAT,BANK,MODEL,GIB,sha


def js(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()


def hashed(v):
    return digest(js(v))


def lines(p):
    return [json.loads(x,object_pairs_hook=unique) for x in p.read_text().splitlines()]


def hashes(p):
    return unique((b,a) for a,b in (s.split('  ') for s in p.read_text().splitlines()))


def timing(seq):
    if not seq:return None
    seq=sorted(seq)
    assert all(isfinite(t) and t>=0 for t in seq)
    n=len(seq)
    return dict(n=n,total=sum(seq),median=median(seq),worst=seq[-1],p95=seq[(95*n+99)//100-1])


def verify(run,source,pin,private=False,reference=None):
    check(run)
    control=hashes(run/'checks.sha256')
    h=hashes(pin)
    assert set(h)=={'inputs.json','guard.mjs','worker/doppler/closure.sha256'}
    assert digest(source.read_bytes())==h['inputs.json']
    pack=read(source)
    mode=pack['mode']
    solo=mode=='alone'
    has=mode!='plain'
    remember=mode in ('alone','together','set')
    assert mode in ('plain','alone','set','together','retrieve')
    tiny=pack['toy']
    fmt=mode if remember else 'set'
    n=4 if tiny else 320
    f=2 if tiny else 20
    cases=pack['cases']
    teach=pack['feedback']
    family=sorted(pack['headers'])
    assert f==len(family) and len(teach)==n and len(cases)==(6 if tiny else 480)
    assert all(set(c)=={'i','id','job','message','text','near'} for c in cases)
    assert len({c['id']for c in cases})==len(cases)
    assert all(q['i']==k for k,q in enumerate(cases))
    roles=pack['role']
    g=pack['grammar']
    end,parts=g['end'],g['parts']
    yn=['0','1']
    sets=['00','10','01','11']
    assert set(teach)<=set(sets)
    targets=[j+'-'+str(p)+'.lesson' for j in family for p in range(2)] if has else []
    assert set(control)=={'events.jsonl','monitor.jsonl','health','features.f32',*targets}
    if private:
        raw=(run/'features.f32').read_bytes()
        assert digest(raw)==control['features.f32']
    with ZipFile(V16/'resident/direct-history.zip')as z:
        hist=z.read('events.jsonl')
        assert digest(hist)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        ref=[json.loads(s) for s in hist.splitlines()]
    facts=next(r['report'] for r in ref if r['event']=='recall')
    assert [q['chosen']for q in facts]==['unit','local']
    tape=lines(run/'events.jsonl')
    mon=lines(run/'monitor.jsonl')
    assert min(x['min']for x in mon)>32*GIB
    assert abs(tape[0]['at']-mon[0]['at'])<10000 and abs(tape[-1]['at']-mon[-1]['at'])<15000
    assert all(0<b['at']-a['at']<15000 for a,b in zip(mon,mon[1:]))
    assert all(a['at']<=b['at']for a,b in zip(tape,tape[1:]))
    for x in tape:
        if 'avail' in x:
            assert x['avail']>32*GIB and x['gtt']>12*GIB
            if 'peak' in x:assert x['peak']<=13*GIB+7835222016
    stream=iter(r for r in tape if r['event']!='progress')
    def take(e,**want):
        row=next(stream)
        assert row['event']==e,(e,row['event'])
        for k,v in want.items():
            assert row[k]==v,(e,k,str(row[k])[:70],str(v)[:70])
        return row
    operations=Counter()
    def work(kind,row,tokens):
        assert tokens>0 and row['visits']==48*tokens
        assert row['upload']==0 and sha(row['routes'])
        assert 0<row['dispatchGroups']<=row['visits'] and row['dispatchGroups']%48==0
        operations[kind]+=tokens
    setup=take('setup',model=MODEL,bankID=ref[0]['bankID'],sequence='0' if tiny else '2',
               input=h['inputs.json'],source=h['worker/doppler/closure.sha256'],
               backend='amd',streamed=False,limit=13*GIB+7835222016)
    take('loaded',bank=BANK,staged=0,resident=15670444032)
    take('audit',phase='before',digest=BANK,bytes=15670444032)
    boot=take('pipeline')
    root=take('root',n=3000,history=CHAT)
    work('root',root,3000)
    assert root['routes']==next(x['routes']for x in ref if x['event']=='root')
    take('recall',phase='old',report=facts)
    role=take('role',n=len(roles))
    work('role',role,len(roles))
    assert sha(role['history'])
    # JS enumerates canonical integer keys before strings such as 00 and 01.
    g['tokens']={k:g['tokens'][k] for k in ['0','1','10','11',*g['tokens']]}
    profile=hashed([roles,g,role['history']])
    def item(job,p):
        return dict(model='sha256:'+MODEL,task=pack['definition'][job],project=p,version=1,profile=profile,lessons=[])
    def remove_timing(v):
        return {k:t for k,t in v.items()if k not in ('offset','ms','load')}
    events=0
    start=0
    previous={}
    predictions={}
    learned=defaultdict(list)
    current={}
    approval={}
    commits=[]
    jobs=defaultdict(float)
    before=[]
    later=[]
    rep=[]
    spent=[]
    activity=0
    survivor={}
    changed=[]
    settled=[]
    reply_time=[]
    def amount(q,style,first):
        words=len(q['message'])+len(parts[style][0])
        if first:words+=len(pack['headers'][q['job']][style])
        return words
    def tail(style):
        return 1+len(end)+(0 if style!='together' else len(parts['together'][1])+1)
    def ask(i,kind,person=None,single=None):
        nonlocal events,start,activity
        q=cases[i]
        j=q['job']
        events+=1
        ctx=dict(kind=kind,i=i,mode=mode,index=person)
        ident='a'+str(events)
        take('observed',attemptId=ident,threadId='projects',participantId='local-owner',
             status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        done=take('settled',context=ctx,attemptId=ident)
        near=q['near'] if mode=='retrieve' and person is None else []
        vote=take('advice',**ctx,job=j,id=q['id'],near=near)
        assert vote['ms']>=done['wall']>0 and sha(vote['witness'])
        settled.append(done['wall'])
        assert vote['before']>=0 and vote['after']>=vote['before']
        activity+=vote['after']-vote['before']
        seq=vote['views']
        task=fmt if person is None else 'alone'
        ids=[person] if person is not None else [0,1] if solo else [2]
        assert [v['index']for v in seq]==ids
        result=''
        for pos,x in zip(ids,seq,strict=True):
            assert x['fmt']==task and x['ms']>=x['load']>=0
            assert x['position']+x['n']<=8192
            assert len(x['fields'])==len(parts[task])
            prediction=''
            for z in x['fields']:
                options=sets if task=='set' else yn
                scores=z['scores']
                assert len(scores)==len(options) and all(map(isfinite,scores))
                assert z['chosen']==options[scores.index(max(scores))]
                assert sha(z['hash']) and type(z['unrestricted']) is int
                prediction+=z['chosen']
            result+=prediction
            k=(j,pos)
            history=previous.get(k) if single is None else single
            assert (x['position'],x['history'])==(history or (3000+role['n'],role['history']))
            count=amount(q,task,not history)
            if task=='together':count+=len(parts[task][1])+1
            assert len(near)==len(set(near))==min(len(learned[j]),4) if (mode=='retrieve' and person is None) else not near
            for index in near:
                assert index in learned[j] and index<min(n,i)
                count+=amount(cases[index],'set',False)+tail('set')
            assert x['n']==count
            work(kind if kind!='stream' else ('early' if i<n else 'later'),x,count)
            assert x['offset']==start and sha(x['feature'])
            stop=start+55296*len(x['fields'])
            if private:assert digest(raw[start:stop])==x['feature']
            start=stop
        assert vote['prediction']==result
        pair=[remove_timing(y)for y in seq]
        if kind=='stream':
            (before if i<n else later).append(vote['ms'])
            if i>=n:reply_time.extend(y['load']for y in seq)
            assert i not in predictions
            predictions[i]=[result,vote['witness'],pair]
        elif kind=='again':
            rep.append(vote['ms'])
            assert predictions[i]==[result,vote['witness'],pair]
        else:
            assert kind=='survivor' and person in [0,1] and len(pair)==1
            survivor[j]=pair[0]
            if solo:assert pair[0]==predictions[i][2][person]
        return vote
    for i,q in enumerate(cases):
        j=q['job']
        vote=ask(i,'stream')
        if i>=n:continue
        decision=teach[i]
        learned[j].append(i)
        ack=take('confirmed',i=i,job=j,truth=decision)
        commits.append(ack['ms'])
        jobs[j]+=ack['ms']
        assert len(ack['proof'])==(len(vote['views']) if remember else 0)
        for x,u in zip(vote['views'],ack['proof']):
            k=(j,u['index'])
            assert x['index']==u['index'] and u['n']==tail(fmt) and sha(u['history'])
            assert u['position']==x['position']+amount(q,fmt,k not in previous)+u['n']
            work('confirmation',u,u['n'])
            previous[k]=(u['position'],u['history'])
        revised=[]
        if has:
            for p in range(2):
                k=j+'-'+str(p)
                lesson=current.setdefault(k,item(j,p))
                lesson['lessons'].append(dict(id=q['id'],text=q['text'],ans=decision[p]))
                approval[k]=digest(js(lesson)+b'\n')
                revised.append(approval[k])
        assert ack['revisions']==revised
        spent.append(ack['stored']['bufferBytes'])
        if i==n-1:
            export=take('exported',receipts=approval)
            assert export['stored']['bufferBytes']==spent[-1]
            assert export['bytes']==sum(len(js(c))+1 for c in current.values())
            for k,hx in approval.items():
                name=k+'.lesson'
                assert control[name]==hx
                if private:assert digest((run/name).read_bytes())==hx
    assert sorted(learned)==family
    for j in family:
        assert len(learned[j])==(2 if tiny else 16)
        ask(next(x['i']for x in cases[n:] if x['job']==j),'again')
    if has:
        for p,j in enumerate(family[:2]):
            itemid=next(x['i']for x in cases[n:] if x['job']==j)
            a=take('removed',job=j,survivor=p,approved=approval[j+'-'+str(p)],reuse=solo)
            extra=sum(amount(cases[i],'alone',k==0)+tail('alone')for k,i in enumerate(learned[j]))
            size=3000+role['n']+extra
            assert a['nTokens']==(0 if solo else extra)
            if solo:
                assert a['work'] is None and previous[j,p]==(size,a['history'])
            else:work('rebuild',a['work'],extra)
            assert sha(a['history']) and 0<=a['removedMS']<=a['ms']
            changed.append([j,p,a['ms'],a['nTokens'],ask(itemid,'survivor',p,(size,a['history']))['ms']])
    assert len(predictions)==len(cases)
    if private:assert start==len(raw)
    assert [x for x in family[:2] if x in survivor]==(family[:2]if has else [])
    if has and not solo:
        assert reference
        with ZipFile(reference)as z:
            src=z.read('events.jsonl')
            assert digest(src)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
            base=json.loads(z.read('audit.json'))
            assert base['mode']=='alone' and len(base['survivor'])==2
            assert base['survivor']==survivor and base['approval']==approval
            assert base['definitions']==pack['definition']
            for q in map(json.loads,src.splitlines()):
                if q['event']=='advice' and q['kind']=='survivor':
                    assert survivor[q['job']]==remove_timing(q['views'][0])
    take('recall',phase='restored',report=facts)
    take('restored',history=CHAT,count=start)
    take('closed',opens=1,closes=1,attempts=events,seen=events)
    x=take('released')
    assert x['retained']['bufferBytes']==x['retained']['slots']==0
    take('audit',phase='after',digest=BANK,bytes=15670444032)
    stop=take('complete')
    assert next(stream,None) is None
    # Independently check each witness using the native JSON encoding, including float representation.
    subprocess.run(['node','-e',"""
const {readFileSync}=require('node:fs'), {createHash}=require('node:crypto'), assert=require('node:assert/strict');
for(const line of readFileSync(process.argv[1],'utf8').trim().split('\\n')){
 const q=JSON.parse(line);
 if(q.event!=='advice')continue;
 const record=[q.prediction,q.views.map(({offset,load,ms,...v})=>v)];
 assert.equal(q.witness,createHash('sha256').update(JSON.stringify(record)).digest('hex'));
}
""",run/'events.jsonl'],check=True)
    assert sum(before+later+commits+rep)<stop['elapsed']
    return dict(mode=mode,toy=tiny,inputs=setup['input'],source=setup['source'],definitions=pack['definition'],
                samples=start,approval=approval,survivor=survivor,decisions=len(predictions),repeat=f,
                events=events,tokens=operations,total_ms=stop['elapsed'],root_ms=root['ms'],role_ms=role['ms'],
                startup_ms=boot['elapsed'],time_early=timing(before),time_later=timing(later),
                time_transfer=timing(reply_time),time_repeat=timing(rep),time_adapt=timing(commits),
                confirmation_by_job=dict(jobs),export_ms=export['ms'],lesson_bytes=export['bytes'],removals=changed,
                history_bytes=spent[-1],peak_confirmed=max(spent),storage=x['peaks'],
                gpu_peak=max(a.get('peak',0)for a in tape),rss=max(a.get('rss',0)for a in tape),
                min_gtt=min(a['gtt']for a in tape if 'gtt'in a),min_ram=min(a['min'] for a in mon),
                service_ns=activity,max_gpu=max(a['peak']for a in mon),root=CHAT,recall=facts)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p=argparse.ArgumentParser()
    for option in ['run','inputs','pin','output']:p.add_argument(option,type=Path)
    p.add_argument('--private',action='store_true')
    p.add_argument('--alone',type=Path)
    a=p.parse_args()
    report=verify(a.run,a.inputs,a.pin,a.private,a.alone)
    print(report['mode'],report['events'],report['total_ms'],report['history_bytes'],save(a.output,report))
