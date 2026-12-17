"""Check an NVIDIA recipient independently of the learner and all later answers."""
from pathlib import Path
from statistics import median
from math import ceil,isfinite
import sys,json,re,struct
from build import MODEL,read,digest,unique,save,ROOT
sys.path.append(str(ROOT.parent/'inkling_warp_v16'))
from records import check as closure
BANK='28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673'
GIB=2**30


def lines(f):
    return [json.loads(v,object_pairs_hook=unique)for v in f.read_bytes().splitlines()]


def stat(v):
    assert all(isfinite(x)and x>=0 for x in v)
    return dict(count=len(v),median=median(v),total=sum(v),p95=sorted(v)[ceil(.95*len(v))-1],maximum=max(v))


def sha(s):
    return isinstance(s,str) and re.fullmatch('[a-f0-9]{64}',s)


def verify(folder,config,top,private=False):
    closure(folder)
    def table(p):
        lines=[q.split('  ')for q in p.read_text().splitlines()]
        return unique([(k,h)for h,k in lines])
    known=table(top)
    assert digest(config.read_bytes())==known['inputs.json']
    p=read(config)
    assert 'feedback'not in p and p['mode']=='plain'
    jobs=sorted(p['headers'])
    m=len(jobs)
    assert m==(2 if p['toy']else 20) and len(p['cases'])==(2 if p['toy']else 160)
    for j in jobs:
        for role in 'AB':
            u=p['registry'][j][role]
            assert u['role']==role and u['job']==j and u['question']==p['definition'][j]
            assert u['checkpoint']==MODEL and sha(u['root'])
            assert u['sha']==known['approved/'+j+'-'+role+'.skill']
    raw=table(folder/'checks.sha256')
    if private:
        data=(folder/'features.f32').read_bytes()
        assert digest(data)==raw['features.f32']
    trace=lines(folder/'events.jsonl')
    monitor=lines(folder/'monitor.jsonl')
    assert len(monitor)>1 and min(r['min'] for r in monitor)>6*GIB
    assert max(r['peak']for r in monitor)>0
    assert all(y['at']>=x['at']for x,y in zip(trace,trace[1:]))
    sequence=iter(v for v in trace if v['event']!='progress')
    def take(op,**want):
        a=next(sequence)
        assert a['event']==op and all(a[k]==v for k,v in want.items()),(op,a['event'],list(want))
        return a
    start=take('setup',backend='nvidia',model=MODEL,input=known['inputs.json'],streamed=False,
               source=known['worker/doppler/closure.sha256'],sequence='0'if p['toy']else'2')
    assert 'nvidia'in start['description'].lower()and start['limit']==13*GIB+7835222016
    assert start['maxBinding']>=5308416*128
    assert min(x['avail']for x in trace if 'avail'in x)>6*GIB
    boot=take('loaded',bank=BANK,resident=15670444032,staged=0)
    one=take('audit',phase='before',bytes=15670444032,digest=BANK)
    begin=take('pipeline')
    admission=take('approved',count=2*m,jobs=m)
    root=take('root',n=3000,visits=144000,upload=0)
    assert sha(root['history'])
    facts=take('recall',phase='old')['report']
    assert [v['chosen']for v in facts]==['unit','local'] and all(sha(v['hash'])for v in facts)
    size=len(p['role'])
    role=take('role',n=size,visits=size*48,upload=0)
    assert sha(role['history']) and role['history']!=root['history']
    saved={}
    first=[]
    decisions=[]
    gone=[]
    offset=0
    def ask(item,roles):
        nonlocal offset
        i=len(decisions)+1
        j,k=item['job'],item['id']
        w=dict(i=item['i'],job=j,id=k,roles=roles)
        take('observed',attemptId='a'+str(i),threadId='transfer',participantId='local-owner',status='completed',error=None,
             modelIdentity='sha256:'+MODEL,adapterIdentities=[])
        settle=take('settled',attemptId='a'+str(i),context=w)
        n=len(p['headers'][j]['set'])+len(item['message'])+len(p['grammar']['parts']['set'][0])
        a=take('answer',**w,history=role['history'],offset=offset,tokens=n,opened=[j+'-'+x+'.skill'for x in roles])
        assert a['ms']>=settle['wall']>0 and sha(a['feature'])
        assert a['learnedMS']+a['readMS']+a['restoreMS']<=a['ms']+.000001
        if private:assert digest(data[offset:offset+55296])==a['feature']
        offset+=55296
        t=a['traffic']
        assert t['visits']==48*n and t['upload']==0 and sha(t['routes']) and t['dispatchGroups']>0
        scores=a['answer']['scores']
        assert len(scores)==4 and all(isfinite(x)for x in scores) and sha(a['answer']['hash'])
        assert a['answer']['chosen']==['00','10','01','11'][scores.index(max(scores))]
        assert set(a['decision'])==set(roles)
        out=''
        for label in roles:
            r=a['decision'][label]
            z,=struct.unpack('<d',bytes.fromhex(r['bits']))
            assert isfinite(z)and r['decision']==str(int(z>=0)) and r['file']==p['registry'][j][label]['sha']
            out+=r['decision']
        assert out==a['output']
        if roles=='AB':
            assert k not in saved
            first.append(a)
            saved[k]=a
        else:
            prev=saved[k]
            assert all(a[y]==prev[y]for y in ('answer','feature','history','traffic','tokens'))
            assert a['decision'][roles]==prev['decision'][roles]
        decisions.append(a)
    for item in p['cases']:ask(item,'AB')
    for j in jobs:
        item=next(k for k in p['cases'] if k['job']==j)
        for drop,keep in [('A','B'),('B','A')]:
            ask(item,keep)
            gone.append(take('revoked',job=j,p=drop))
    if private:assert offset==len(data)
    take('recall',phase='restored',report=facts)
    take('restored',history=root['history'],offset=offset)
    take('closed',opens=1,closes=1,attempts=len(decisions),seen=len(decisions))
    state=take('released')['lessons']
    assert not any(state['retained'].values())
    end=take('audit',phase='after',bytes=15670444032,digest=BANK)
    final=take('complete')
    assert next(sequence,None)is None
    assert final['peak']<=start['limit'] and final['live']<16*1024**2
    return dict(transfer=digest(top.read_bytes()),jobs=m,device=start['description'],history=root['history'],facts=facts,
                replies=len(first),survivors=len(gone),root=root['ms'],role=role['ms'],register=admission['ms'],
                use=stat([v['ms']for v in first]),access=stat([v['learnedMS']for v in first]),
                restore=stat([v['restoreMS']for v in first]),cold=stat([next(x['ms']for x in first if x['job']==j)for j in jobs]),
                removal=stat([v['disabled']for v in gone]),enable=stat([v['enabled']for v in gone]),
                checks=stat([v['ms']for v in decisions[len(first):]]),raw=raw['features.f32'],sample_bytes=offset,
                peak_device=final['peak'],release=final['live'],peak_rss=max(x.get('rss',0)for x in trace),
                available_low=min(r['min']for r in monitor),snapshot=state['peaks'],total=final['elapsed'],
                preflight=begin['elapsed'],begin_check=one['ms'],end_check=end['ms'],load=boot['elapsed'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run,conf,pins,out=map(Path,sys.argv[1:5])
    result=verify(run,conf,pins,'--private'in sys.argv)
    print(result['replies'],result['survivors'],result['total'],save(out,result))
