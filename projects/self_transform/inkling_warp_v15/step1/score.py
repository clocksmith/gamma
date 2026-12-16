"""Grade open GPU receipts. Require complete evidence before producing a scorecard."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import sys

from fixture import TICKETS, DEFAULTS, DESKS, truth
from repair import POST as SOURCE

ARMS = ('full', 'short')
MODEL = 'ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
INPUT = 'e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52'
BANK = '28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673'
BASE = Path(__file__).resolve().parent
GIB = 2**30
ALL = list(product(range(4),range(2),range(len(TICKETS))))
BRANCHES = list(product(range(4),range(2)))


def key(x):
    return sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()


def verify_inputs(p):
    assert __debug__ and sha256(p.read_bytes()).hexdigest()==INPUT
    assert sha256((BASE/'FREEZE.sha256').read_bytes()).hexdigest()=='6c73a83e6e79b9dc6b852c3fd040db246a3dee40591861eb38dcd3c61578de47'
    for row in (BASE/'FREEZE.sha256').read_text().splitlines():
        h,path=row.split()
        assert sha256((BASE/path).read_bytes()).hexdigest()==h
    v=json.loads(p.read_bytes())
    assert [q['text'] for q in v['cases']]==list(TICKETS)
    assert [len(c) for c in v['chats']]==[3000]*4
    assert [i for i,t in enumerate(zip(*v['chats'])) if len(set(t))>1]==[130,155,2719,2731]
    assert [a['name'] for a in v['arms']]==list(DESKS)
    assert all(1500<a['wordTokens']<2200 and a['maxShort']<=400 for a in v['arms'])
    assert Counter(truth(*k)[0] for k in ALL)==dict(run=84,ask=20,stop=24)
    assert sum(truth(h,0,i)!=truth(h,1,i) for h,i in product(range(4),range(16)))==25
    return v


def retrieval(pack):
    # Reuse the published retriever, with the actual request text and no keys.
    js="""import {supplement} from './rivals.mjs';
import {readFileSync} from 'node:fs';
const p=JSON.parse(readFileSync(0));
console.log(JSON.stringify(p.arms.map(d=>p.cases.map(t=>supplement('short',d,t.text)))));
"""
    data=subprocess.check_output(['node','--input-type=module','-e',js],
                                  input=json.dumps(pack).encode(),cwd=BASE)
    return json.loads(data)


def digest(h):
    assert len(h)==64 and int(h,16)>=0


def choice(row,options):
    digest(row['hash'])
    assert len(options)==len(row['scores']) and all(map(math.isfinite,row['scores']))
    assert row['chosen']==options[row['scores'].index(max(row['scores']))]
    return row['chosen']


def order(h,d):
    return sorted(range(len(TICKETS)),key=lambda i:key([[16001,h,d],i]))


def validate_call(e,pack,index):
    h,d,i,arm=e['h'],e['d'],e['i'],e['arm']
    assert (h,d,i) in ALL and arm in ARMS and i==order(h,d)[e['rank']]
    assert 0<=e['load']<=e['first']<=e['wall'] and e['retrieval']>=0
    q=pack['cases'][i]
    opt=pack['arms'][d]
    assert e['question']==len(q['ids'])
    if arm=='full':
        assert e['suffix']==0 and e['added']==len(opt['full']) and e['selected']==[0,1,2,3]
    else:
        info=index[d][i]
        assert e['added']==info['n']<=400 and e['selected']==info['selected']
        assert e['suffix']==len(info['ids'])
    assert e['visits']==48*e['n']
    assert e['n']==e['suffix']+e['question']+e['output']
    fields=e['fields']
    assert e['hashes']==[u['hash'] for u in fields]
    a=choice(fields[0],['ask','stop','run'])
    assert len(fields)==(3 if a=='run' else 1)
    values=[a]
    if a=='run':
        values.extend([choice(fields[1],['unit','full']),choice(fields[2],['local','cloud'])])
    assert values==e['outcome']
    parts=pack['grammar']['parts']
    assert e['output']==sum(len(v)+1 for v in parts[:len(values)])+len(parts[-1])
    return tuple(values)


def read_run(path):
    return list(map(json.loads,path.read_text().splitlines()))


def interim(path,pack,index):
    rows=read_run(path)
    actual={a:{} for a in ARMS}
    for e in rows:
        if e['event']=='decision' and e['phase']=='warm':
            k=(e['h'],e['d'],e['i'])
            assert k not in actual[e['arm']]
            actual[e['arm']][k]=validate_call(e,pack,index)
    keys=actual['full'].keys() & actual['short'].keys()
    print('partial pairs only',len(keys),{a:sum(actual[a][k]==truth(*k) for k in keys) for a in ARMS})
    print('recalls',[(r['h'],r['d'],r['arm'],[s['chosen'] for s in r['report']])
                     for r in rows if r['event']=='recall' and r['phase']!='reset'][-6:])
    print('last',rows[-1]['event'])


if __name__=='__main__' and sys.argv[1:2]==['partial']:
    inputs=verify_inputs(Path(sys.argv[2]))
    index=retrieval(inputs)
    for f in sys.argv[3:]:
        interim(Path(f),inputs,index)



def validate_session(folder,pack,index,backend,partial=False):
    """Read a complete, synchronized stream. Exclude probes and duplicate first calls."""
    seq=read_run(folder/'events.jsonl')
    assert seq and all(a['at']<=b['at'] for a,b in zip(seq,seq[1:]))
    assert not any(x['event'] in ('guard','gpu_error','error') for x in seq)
    start=seq[0]
    assert start['event']=='setup' and start['model']==MODEL and start['input']==INPUT
    assert start['bankID']=='185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847'
    assert start['source']==SOURCE and start['backend']==backend
    jet=int(backend=='nvidia')
    assert int(start['streamed'])==jet
    assert start['sequence'] and set(start['sequence'])<=set('0123')
    assert len(set(start['sequence']))==len(start['sequence'])
    for e in seq:
        if 'peak' in e:
            assert 0<=e['live']<=e['peak']<=13*GIB
            assert e['avail']>(3.5 if jet else 32)*GIB
        if 'visits' in e:
            n=e['tokens'] if e['event']=='prefix' else e['n']
            assert e['visits']==48*n
            digest(e['routes'])
    stream=iter(e for e in seq if e['event']!='progress')

    def take(name,**kw):
        e=next(stream,None)
        assert e and e['event']==name, (name,kw,e and e['event'])
        for k,x in kw.items():
            assert e[k]==x,(name,k,e[k],x)
        return e

    take('setup')
    take('loaded',bank=BANK,staged=7835222016,resident=7835222016)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    take('pipeline')

    def probe(h,d,arm,phase):
        e=take('recall',h=h,d=d,arm=arm,phase=phase)
        assert len(e['report'])==2
        for q,x in zip(pack['recall'],e['report']):
            choice(x,q['options'])
        return e['report']

    def prefix(h,d,arm,length,past):
        e=take('prefix',h=h,d=d,arm=arm,tokens=length,n=length+past)
        digest(e['signature'])
        assert e['prefill']>0 and e['bytes']>e['kv']>0
        return e

    calls={};direct={};fix={};probes={};roots={};starts={}
    for h in map(int,start['sequence']):
        if partial and not any(e['event']=='doneDesk' and e['h']==h for e in seq):
            break
        roots[h]=prefix(h,None,'chat',3000,0)
        probes[h]=probe(h,None,'chat','old')
        for d in ([1,0] if (h+jet)%2 else [0,1]):
            if partial and not any(x['event']=='doneDesk' and x['h']==h and x['d']==d for x in seq):
                return calls,starts,probes,direct,fix,roots
            schedule=order(h,d)
            arms=['short','full'] if (h+d+jet)%2 else ['full','short']
            for a in arms:
                branch=(h,d,a)
                starts[branch]=prefix(h,d,a,len(pack['arms'][d][a]),3000)
                testing=take('decision',h=h,d=d,arm=a,i=schedule[0],phase='direct',rank=0)
                validate_call(testing,pack,index)
                direct[branch]=testing
                receipt=take('repair',h=h,d=d,arm=a,i=schedule[0],n=testing['output']+testing['question'])
                assert min(receipt[k] for k in ['restore','rebuild','hash','replay'])>0
                digest(receipt['digest'])
                fix[branch]=receipt
                probes[branch]=probe(h,d,a,'active')
            for r,i in enumerate(schedule):
                for a in (arms if r%2==0 else arms[::-1]):
                    row=take('decision',h=h,d=d,arm=a,i=i,rank=r,phase='warm')
                    validate_call(row,pack,index)
                    if r==0:
                        for field in ('hashes','outcome','selected','added','routes','output','n'):
                            assert row[field]==direct[h,d,a][field],(h,d,a,field)
                    assert (h,d,i,a) not in calls
                    calls[h,d,i,a]=row
            assert probe(h,d,'chat','reset')==probes[h]
            take('doneDesk',h=h,d=d)
        take('doneChat',h=h)
    if not partial:
        take('audit',phase='after',digest=BANK,bytes=7835222016)
        last=take('complete')
        assert next(stream,None) is None
        assert (folder/'health').read_text().strip()=='ok'
        assert (folder/'status').read_text().strip()=='0'
        monitor=read_run(folder/'monitor.jsonl')
        assert monitor and min(m['min'] for m in monitor)>(3.5 if jet else 32)*GIB
        assert max(m['peak'] for m in monitor)>0
        assert abs(monitor[0]['at']-start['at'])<10000 and abs(last['at']-monitor[-1]['at'])<15000
        assert all(0<b['at']-a['at']<15000 for a,b in zip(monitor,monitor[1:]))
        assert len(calls)==len(start['sequence'])*64
    return calls,starts,probes,direct,fix,roots


def combine(folders,pack,index,backend):
    sets=tuple({} for _ in range(6))
    ids=''
    for folder in folders:
        ids+=read_run(folder/'events.jsonl')[0]['sequence']
        for target,part in zip(sets,validate_session(folder,pack,index,backend)):
            assert not target.keys() & part.keys()
            target.update(part)
    assert ids==('0312' if backend=='amd' else '2130')
    assert len(sets[0])==256 and len(sets[1])==len(sets[3])==len(sets[4])==16
    return sets


def times(values):
    xs=sorted(values)
    return {'median':round(median(xs)/1000,4),'p95':round(xs[math.ceil(.95*len(xs))-1]/1000,4),
            'total':round(sum(xs)/1000,4)}


def correct_switches(answers,keys,axis):
    # Hold all but one fact or desk constant and require both endpoints.
    other=lambda h,d,i: (h^2,d,i) if axis==0 else (h^1,d,i) if axis==1 else (h,1-d,i)
    pairs=[(k,other(*k)) for k in sorted(keys) if k<other(*k) and other(*k) in keys]
    sensitive=[(a,b) for a,b in pairs if truth(*a)!=truth(*b)]
    return {'required':len(sensitive),
            'both_exact':sum(answers[a]==truth(*a) and answers[b]==truth(*b) for a,b in sensitive),
            'no_change':sum(answers[a]==answers[b] for a,b in sensitive),
            'needless_change':sum(answers[a]!=answers[b] for a,b in pairs if truth(*a)==truth(*b)),
            'invariant':len(pairs)-len(sensitive)}


def default_dependence(pred):
    # Post-hoc diagnostic. A reply impossible under any pair of remembered
    # defaults also needs a policy or ticket correction. The converse is inconclusive.
    outcomes=Counter()
    for (h,d,i),reply in pred.items():
        allowed={truth(v,d,i) for v in range(4)}
        if len(allowed)==1:
            outcomes['fixed']+=1
            outcomes['fixed_right']+=int(reply==truth(h,d,i))
        if reply==truth(h,d,i):
            continue
        if reply in allowed:
            outcomes['valid_if_defaults_changed']+=1
        else:
            outcomes['invalid_for_all_defaults']+=1
    return dict(outcomes)


def reuse(record,branches):
    # Cost of serving k independent continuations of the *same* cache image,
    # once per policy and chat. Include one cache capture and all warm restores.
    calls,starts=record[:2]
    costs={}
    for arm in ARMS:
        totals=[]
        correct=[]
        for h,d in branches:
            head=starts[h,d,arm]
            t=sum(head[k] for k in ('restore','prefill','save'))
            hits=0
            times_by_k=[]
            hits_by_k=[]
            for i in order(h,d):
                item=calls[h,d,i,arm]
                t+=item['wall']
                hits+=tuple(item['outcome'])==truth(h,d,i)
                times_by_k.append(t)
                hits_by_k.append(hits)
            totals.append(times_by_k)
            correct.append(hits_by_k)
        costs[arm]={'cumulative_s':[round(sum(k)/1000,3) for k in zip(*totals)],
                    'correct':[sum(k) for k in zip(*correct)]}
    return costs


def summarize(record):
    calls,starts,probes,direct,fix,roots=record
    out={'chat':times(r['prefill'] for r in roots.values())}
    branches=sorted(set((h,d) for h,d,_,_ in calls))
    keys=sorted(set(k[:3] for k in calls))
    acc={}
    values={}
    for arm in ARMS:
        result={k:calls[*k,arm] for k in keys}
        pred=values[arm]={k:tuple(v['outcome']) for k,v in result.items()}
        hits=acc[arm]={k for k in keys if pred[k]==truth(*k)}
        errors=Counter()
        for k in keys:
            target=truth(*k)
            if pred[k][0]!=target[0]:
                errors[target[0]+' as '+pred[k][0]]+=1
            elif pred[k]!=target:
                errors['+'.join(name for j,name in enumerate(('action','suite','runner')) if pred[k][j]!=target[j])]+=1
        act=[(*x,arm) for x in branches]
        pre=[starts[k] for k in act]
        warm=list(result.values())
        cold_first=[starts[k]['prefill']+direct[k]['first'] for k in act]
        cold=[starts[k]['prefill']+direct[k]['wall'] for k in act]
        switch=[starts[k]['restore']+starts[k]['prefill']+starts[k]['save']+direct[k]['wall'] for k in act]
        undo=[fix[k]['restore']+fix[k]['rebuild'] for k in act]
        recall={}
        for j,label in enumerate(('early','recent')):
            initial=lambda h:probes[h][j]['chosen']==DEFAULTS[h][j]
            active=lambda h,d:probes[h,d,arm][j]['chosen']==DEFAULTS[h][j]
            recall[label]={'base':sum(initial(h) for h in roots),'active':sum(active(*k) for k in branches),
                           'lost':[list(k) for k in branches if initial(k[0]) and not active(*k)]}
        out[arm]=dict(total=len(keys),correct=len(hits),
            byDesk={d:sum(k[1]==i for k in hits) for i,d in enumerate(DESKS)},
            dependence=default_dependence(pred),action=sum(pred[k][0]==truth(*k)[0] for k in keys),
            byAction={a:[sum(truth(*k)[0]==a for k in hits),sum(truth(*k)[0]==a for k in keys)]
                      for a in ('run','ask','stop')},errors=dict(errors),recall=recall,
            sensitive={dim:correct_switches(pred,keys,j) for j,dim in enumerate(('early','recent','desk'))},
            prefix_tokens=sorted({r['tokens'] for r in pre}),
            token_range=[min(r['added'] for r in warm),max(r['added'] for r in warm)],
            prefill_s=times(r['prefill'] for r in pre),cold_first_s=times(cold_first),
            cold_reply_s=times(cold),with_snapshot_s=times(switch),
            repair_s=times(undo),verification_s=times(fix[k]['hash']+fix[k]['replay'] for k in act),
            cold_commit_s=times(x+y for x,y in zip(switch,undo)),
            warm_first_s=times(r['first'] for r in warm),warm_s=times(r['wall'] for r in warm),
            warm_hit_s=times(result[k]['wall'] for k in hits) if hits else None,
            preparation_and_16_s=times(starts[b]['restore']+starts[b]['prefill']+starts[b]['save']+
                sum(result[k]['wall'] for k in keys if k[:2]==b[:2]) for b in act),
            warm_upload_GB=round(sum(e['upload'] for e in warm)/1e9,2),
            history_bytes=sorted({e['bytes'] for e in pre}),
            query_peer_motion=sum(e['before']!=e['after'] for e in warm),
            retrieval_ms=round(median(e['retrieval'] for e in warm),3))
    f,s=[acc[a] for a in ARMS]
    out['paired']={'both':len(f&s),'full_only':len(f-s),'short_only':len(s-f),
                   'neither':len(keys)-len(f|s),'same_response':sum(values['full'][k]==values['short'][k] for k in keys)}
    out['full_only_loss']=[k for k in out['full']['recall']['recent']['lost']
                           if k not in out['short']['recall']['recent']['lost']]
    if len(keys)==128:
        out['reuse']=reuse(record,branches)
        for a in ARMS:
            assert out['reuse'][a]['correct'][-1]==out[a]['correct']
            assert abs(out['reuse'][a]['cumulative_s'][-1]-out[a]['preparation_and_16_s']['total'])<.001
        out['decision']={'short_stop':len(s)>=109,'short_below_70':len(s)<90,
                         'lost_recent_only_full':bool(out['full_only_loss']),
                         'switch_cost':out['full']['cold_first_s']['median']>=2*out['short']['cold_first_s']['median']}
    return out
