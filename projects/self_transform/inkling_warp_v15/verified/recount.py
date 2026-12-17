"""Check each verified conditional choice using the independently recorded serial execution."""
from collections import Counter
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

from artifact import BASE, ROOT, MODEL, encode
from build import DATA

sys.path.insert(0,str(BASE))
from replay import GIB, BANK, choice, digest, key, order, read_run
from adjudicate import score

METHODS=['serial','linear','joined']
BYTES=7835222016
OPTIONS=['0','1']


def summary(seq):
    a=sorted(seq)
    return dict(n=len(a),median=round(median(a),4),p95=round(a[ceil(.95*len(a))-1],4),total=round(sum(a),4))


def serial(p):
    return {k:p[k] for k in ('scores','chosen','hash')}


def path(c,query,expected):
    arm=c['arm']
    starts=len(query['ids'])+5
    joined=arm=='joined' and 2<=starts-64<32
    assert c['entry']==key(query) and c['fuse']==joined
    assert c['guess']==(None if arm=='serial' else expected)
    assert 0<=c['load']<=c['first']<=c['wall'] and 0<=c['verify']<=c['wall']
    assert c['cpu']>=0 and c['cpu']+c['load']<=c['first']
    digest(c['history'])
    accepted=[]
    todo=c['attempts']
    assert 1<=len(todo)<=4
    token_visits=uploaded=0
    def trace(s,n):
        nonlocal token_visits,uploaded
        assert s['visits']==n*48 and s['upload']>=0
        digest(s['routes'])
        token_visits+=s['visits']
        uploaded+=s['upload']
    if joined:trace(c['startStats'],64)
    else:assert c['startStats'] is None
    for pos,a in enumerate(todo):
        assert a['offset']==pos<=len(accepted)<4
        if arm=='serial' or (pos==0 and not joined):
            n=[starts,5,5,4][pos]
            assert a['n']==n and len(accepted)==pos and 'fields' not in a
            choice(a['field'],OPTIONS)
            accepted.append(serial(a['field']))
        else:
            lengths=[starts-64,5,5,4][pos:]
            n=sum(lengths)
            assert a['n']==n and len(a['fields'])==4-pos and 'field' not in a
            assert a['job']==dict(keep=lengths[0],width=16,n=n,slots=48,attention=48,scale=96,convolution=192)
            assert (a['keptSerial']>0)==(n>=32)
            assert a['head']>0 and a['hidden']>0
            for v in a['fields']:choice(v,OPTIONS)
            for j,f in enumerate(a['fields'],pos):
                if j<len(accepted):
                    assert f==accepted[j]
                else:
                    accepted.append(f)
                    if f['chosen']!=expected[j]:break
        trace(a,n)
        assert a['accepted']==len(accepted)
    assert accepted==c['fields'] and len(accepted)==4
    return dict(tokens=token_visits//48,upload=uploaded)


def run(folder,worker):
    assert (folder/'health').read_text().strip()=='ok' and (folder/'status').read_text().strip()=='0'
    events=read_run(folder/'events.jsonl')
    monitor=read_run(folder/'monitor.jsonl')
    data=ROOT/'receipts/task/inputs.json'
    assert sha256(data.read_bytes()).hexdigest()==DATA
    raw=json.loads(data.read_bytes())
    rows=json.loads((BASE/'requests.json').read_bytes())
    program=(ROOT/'receipts/task/review.json').read_bytes()
    plan=json.loads(program)
    assert plan.pop('sha256')==sha256(encode(plan)).hexdigest()
    assert plan['model']==MODEL and len(program)<=16384 and raw['packet']==sha256(program).hexdigest()
    assert min(w['min'] for w in monitor)>32*GIB and max(w['peak'] for w in monitor)>0
    assert all(0<y['at']-x['at']<15000 for x,y in zip(monitor,monitor[1:]))
    assert abs(monitor[0]['at']-events[0]['at'])<10000 and abs(monitor[-1]['at']-events[-1]['at'])<15000
    assert all(x['at']<=y['at'] for x,y in zip(events,events[1:]))
    for e in events:
        if 'live' in e:assert 0<=e['live']<=e['peak']<=13*GIB and e['avail']>32*GIB and e['gtt']>12*GIB
    stream=iter(e for e in events if e['event']!='progress')
    def take(kind,**values):
        r=next(stream,None)
        assert r and r['event']==kind,(kind,r and r['event'])
        for k,v in values.items():assert r[k]==v,(kind,k,v,r.get(k))
        return r
    def recall(phase):
        r=take('recall',phase=phase,arm='chat')['report']
        return [(choice(e,x['options']),e['hash']) for e,x in zip(r,raw['recall'],strict=True)]
    env=take('setup',source=worker,model=MODEL,input=DATA,backend='amd',streamed=False)
    test=env['sequence']=='1'
    assert env['sequence'] in ['0','1']
    take('loaded',bank=BANK,staged=BYTES,resident=BYTES)
    take('audit',phase='before',digest=BANK,bytes=BYTES)
    boot=take('pipeline')
    verified=take('program',bytes=len(program),id=raw['packet'])
    catalog=json.loads((BASE/'receipts/scores.json').read_bytes())
    def memo(kind,name,ids):
        return take(kind,history=catalog['review']['prefixes'][name],visits=len(ids)*48,
          ticket=key([['private',name],DATA,MODEL,env['bankID'],key(ids)]))
    base=memo('root','chat',raw['chat'])
    initial=recall('old')
    role=memo('role','fixed',raw['chat']+plan['prefix'])
    fixed={e['i']:list(map(serial,e['fields'])) for e in read_run(BASE/'receipts/preview/events.jsonl')
           if e['event']=='review' and not e['repeat'] and e['arm']=='fixed'}
    assert len(fixed)==64
    code=json.loads((BASE/'receipts/controls.json').read_bytes())['code']
    index=order(64,16161)
    if test:
        index=[next(i for i in index if a<=len(raw['cases'][i]['ids'])-59<b) for a,b in [(32,128),(0,18),(18,32)]]
    timing={k:[] for k in METHODS}
    results={k:{} for k in METHODS}
    completed=0
    for rank,i in enumerate(index):
        q=raw['cases'][i]
        item=rows[i]
        tag=item['id']
        records={}
        for t in order(3,16162,rank):
            arm=METHODS[t]
            ctx=dict(rank=rank,i=i,arm=arm)
            r=take('computed',**ctx)
            records[arm]=r
            attempt='a'+str(sum(map(len,timing.values()))+1)
            take('observed',status='completed',attemptId=attempt,participantId='local-owner',
                 threadId='review-logical',adapterIdentities=[],modelIdentity='sha256:'+MODEL,error=None)
            s=take('settled',attemptId=attempt,context=ctx)
            assert s['wall']>=r['wall']
            results[arm][tag]=''.join(choice(p,OPTIONS) for p in r['fields'])
            timing[arm].append(dict(index=i,ms=s['wall'],active=r['before']!=r['after'],
               first=r['first'],cpu=r['cpu'],copy=r['load'],verify=r['verify'],fuse=r['fuse'],
               attempts=len(r['attempts']),**path(r,q,code[tag])))
        assert records['serial']['fields']==fixed[i]
        state=[records[arm]['history']==records['serial']['history'] for arm in METHODS]
        logits=[[a['hash']==b['hash'] for a,b in zip(records[arm]['fields'],fixed[i],strict=True)] for arm in METHODS]
        mismatch=not (all(state) and all(map(all,logits)))
        take('parity',i=i,rank=rank,state=state,logits=logits,mismatch=mismatch)
        completed+=1
        if mismatch:break
        assert all(records[arm]['fields']==fixed[i] for arm in METHODS)
    assert initial==recall('restored')
    reset=take('restored',completed=completed,history=base['history'],mismatch=mismatch)
    take('closed',attempts=3*completed,seen=3*completed,opens=1,closes=1)
    take('audit',phase='after',digest=BANK,bytes=BYTES)
    end=take('complete')
    assert next(stream,None) is None
    shared=dict(boot=boot['elapsed'],program=verified['ms'],base=base['ms'],prefix=role['ms'],recovery=reset['ms'])
    report=dict(test=test,count=completed,failed=mismatch,elapsed=end['elapsed'],shared=shared,
                initial=[y[0] for y in initial],peak=max(e.get('peak',0) for e in events),
                sampled_rss=max(e.get('rss',0) for e in events),snapshots=base['bytes']+role['bytes'],
                packet=len(program),rows=timing)
    if test or mismatch:return report
    assert completed==64 and all(r==results['serial'] for r in results.values())
    truth=json.loads((BASE/'judge.json').read_bytes())
    assert truth==json.loads((BASE/'author.json').read_bytes())
    report['quality']=score(rows,truth,results['serial'])
    summary_cost={}
    for name,v in timing.items():
        costs={k:summary(e[k] for e in v) for k in ('ms','cpu','first','copy','verify','tokens','upload')}
        costs['busy']=sum(x['active'] for x in v)
        costs['fused']=sum(x['fuse'] for x in v)
        costs['attempts']=dict(Counter(x['attempts'] for x in v))
        costs['charged']=costs['ms']['total']+sum(shared.values())
        summary_cost[name]=costs
    report['cost']=summary_cost
    rival=min(summary_cost[k]['charged'] for k in ('serial','linear'))
    report['gain']=1-summary_cost['joined']['charged']/rival
    report['repeat_gain']=1-summary_cost['joined']['ms']['total']/min(summary_cost[k]['ms']['total'] for k in ('serial','linear'))
    report['advance']=report['gain']>=.05
    return report


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    data=run(Path(sys.argv[1]),sys.argv[2])
    print(json.dumps(data,sort_keys=True,indent=2))
