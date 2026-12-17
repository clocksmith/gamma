"""Read the full local scheduler journal. Score syntax and behavior with the independent grader."""
from collections import Counter
import json
import struct
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from tokenizers import Tokenizer
from pack import HERE, MODEL, DESIGNS, checked, encode
from input import REQUESTS, TOKENIZER, make
import referee
from build import INPUT

GRAMMAR=HERE.parent.parent/'inkling_warp_v12/languages'
sys.path.insert(1,str(GRAMMAR))
sys.path.insert(1,str(HERE.parent/'step1'))
from score import choice, digest, read_run, key, times, BANK, GIB

CLOSURE='1368c6a73f05596b5bcf1b527aba0e387f046a97d6f115ee15977d5010fffcde'
MODES='plain shots retrieve write repeat find middle passes both layers static'.split()
KINDS=['search','code']


def check():
    if not __debug__: raise RuntimeError('Run without -O')
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,name=line.split()
        checked(HERE/name,h)
    checked(GRAMMAR/'semantics.py','b6ba0ae5d4531427c4158a8f3325be2fd543961452b91c77d3c39805b7f38830')
    data=checked(HERE/'author.json','f6dddda3786aa85804f53d99d5ff788ca5dbfed400b15b390ff6f48ea708432d')
    assert json.loads(data)==referee.answers()
    requests=json.loads(checked(HERE/'requests.json',REQUESTS))
    assert len(requests)==8 and set(DESIGNS)==set(MODES)
    return requests


def ordinary(requests):
    import plain
    output=[]
    for q in requests:
        t=perf_counter_ns()
        action=plain.search(q['search'])
        mid=perf_counter_ns()
        source=plain.code(q['code'])
        end=perf_counter_ns()
        assert isinstance(source,str) and action in list('ABCDE')
        output.append(dict(id=q['id'],action=action,text=source,search_ns=mid-t,code_ns=end-mid))
    return output


def schedule():
    yield from [('initial','plain','search'),('initial','middle','search'),('initial','write','code'),
                ('together','passes','code'),('remove-write','middle','search'),('together','passes','search'),
                ('remove-middle','write','code'),('cancel','passes','code'),('restored','plain','search')]
    def order(n,seed):return sorted(range(n),key=lambda i:key([seed,i]))
    for j in order(22,[16091]):
        mode,kind=MODES[j//2],KINDS[j%2]
        for i in order(8,[16092,kind]):
            yield ('compare',mode,kind,i,j)


def verify(folder,pack):
    seq=read_run(folder/'events.jsonl')
    assert (folder/'status').read_text().strip()=='0' and (folder/'health').read_text().strip()=='ok'
    assert all(x['at']<=y['at'] for x,y in zip(seq,seq[1:]))
    m=read_run(folder/'monitor.jsonl')
    assert min(x['min'] for x in m)>32*GIB and max(x['peak'] for x in m)>0
    assert abs(seq[0]['at']-m[0]['at'])<10000 and abs(seq[-1]['at']-m[-1]['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(m,m[1:]))
    for r in seq:
        if 'peak' in r:
            assert r['live']<=r['peak']<=13*GIB and r['avail']>32*GIB and r['gtt']>12*GIB
        if 'visits' in r:
            assert r['visits']==48*r['n']
            digest(r['routes'])
    stream=iter(r for r in seq if r['event']!='progress')

    def take(event,**kw):
        r=next(stream,None)
        assert r and r['event']==event, (event,r and r['event'])
        for k,v in kw.items():
            assert r[k]==v,(event,k,v,r[k])
        return r

    take('setup',model=MODEL,input=INPUT,source=CLOSURE,backend='amd',sequence='0',streamed=False)
    take('loaded',bank=BANK,resident=7835222016,staged=7835222016)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    take('denied',badModel=True,altered=True,unknown=True)
    take('pipeline')
    root=take('context',n=3000,kv=4096*(40*1024+8*3000))
    digest(root['signature'])
    def probe(tag):
        report=take('recall',phase=tag)['report']
        for a,b in zip(report,pack['recall'],strict=True):choice(a,b['options'])
        return report
    initial=probe('old')
    masks={}
    names={}
    from hashlib import sha256
    for name in set(sum(DESIGNS.values(),[])):
        b=encode(name)
        names[name]='sha256:'+sha256(b).hexdigest()
        masks[name]=''.join('1' if any(struct.unpack_from('<fff',b,12132+12*s)) else '0' for s in range(48))
    calls,each,logits={},{},{}
    branch=None
    for n,params in enumerate(schedule(),1):
        phase,mode,kind=params[:3]
        i,j=params[3:] or (0,0)
        ctx=dict(phase=phase,mode=mode,kind=kind,i=i,ordinal=j)
        design=DESIGNS[mode]
        ids=[names[k] for k in design]
        counts=[masks[k] for k in design]
        bound=take('bound',ids=ids) if ids else None
        first=not branch
        profile=pack['profiles'][kind]
        extra=sum(len(profile['demo'][k]['ids']) for k in profile['fixed']) if mode=='shots' else 0
        length=len(profile['role'])+extra
        if first:
            branch=take('branch',mode=mode,kind=kind,phase=phase,ordinal=j,ids=ids,counts=counts,n=length)
            digest(branch['signature'])
        if phase=='cancel':
            interrupt=take('interrupt',**ctx,ids=ids,counts=counts)
            assert interrupt['first']==logits['together','passes','code']['firstHash']
        else:
            out=take('output',**ctx,ids=ids,counts=counts,prefix=length)
            tokens=out['tokens']
            assert all(type(t) is int and 0<=t for t in tokens)
            if kind=='search':
                assert len(tokens)==1 and 32<=tokens[0]<=36
            else:
                assert 1<=len(tokens)<=96 and 200010 not in tokens[:-1]
                assert tokens[-1]==200010 or len(tokens)==96
            assert out['n']==len(tokens)-1+out['extra']+len(pack['cases'][i][kind]['ids'])
            assert out['first']<=out['wall'] and out['prepare']<=out['first']
            digest(out['logits']);digest(out['firstHash'])
            sel=out['selected']
            if mode=='retrieve':
                assert len(set(sel))==len(sel)==4 and out['extra']==sum(len(profile['demo'][k]['ids']) for k in sel)
            else:assert out['extra']==0 and sel==(profile['fixed'] if mode=='shots' else [])
            if phase!='compare':logits[phase,mode,kind]=out
        unbound=take('unbound',ids=ids) if ids else None
        attempt='a'+str(n)
        take('observed',participantId='local-owner',threadId='workbench',attemptId=attempt,modelIdentity='sha256:'+MODEL,
             adapterIdentities=ids,status='cancelled' if phase=='cancel' else 'completed')
        timing=take('settled',attemptId=attempt,context=ctx)
        if phase=='compare':
            assert (mode,kind,i) not in calls
            calls[mode,kind,i]=dict(**out,settled=timing['wall'],firstCall=first,
                bind=bound['ms'] if ids else 0,detach=unbound['ms'] if ids else 0,extraGpu=bound['bytes'] if ids else 0)
            each[mode,kind]=each.get((mode,kind),0)+1
            if each[mode,kind]==8:
                take('return',mode=mode,kind=kind,ordinal=j,signature=root['signature'])
                branch=None
        else:branch=None
        if phase=='restored':
            assert probe('cancel')==initial
            take('clean',tag='cancel',signature=root['signature'])
            for m,k,s in [('plain','search','restored'),('middle','search','remove-write'),('write','code','remove-middle')]:
                for attr in ['ids','logits','routes','firstHash']:
                    assert logits[s,m,k][attr]==logits['initial',m,k][attr]
            take('isolation',base=logits['initial','plain','search']['logits'],middle=logits['initial','middle','search']['logits'],
                 write=logits['initial','write','code']['logits'],combined=logits['together','passes','code']['logits'])
    assert n==185 and len(calls)==176 and list(each.values())==[8]*22
    assert calls['passes','code',0]['logits']==logits['together','passes','code']['logits']
    tail=len(pack['cases'][0]['search']['ids'])+2
    published=take('public',n=tail,total=3000+tail)
    digest(published['signature'])
    kept=probe('committed')
    assert probe('restore')==initial
    take('clean',tag='restore',signature=root['signature'])
    take('closed',opens=1,closes=1,seen=185,attempts=185)
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    end=take('complete')
    assert next(stream,None) is None
    return calls,dict(initial=[r['chosen'] for r in initial],committed=[r['chosen'] for r in kept],
            root=root,public=published,elapsed=end['elapsed'],
            largest_branch=max(r['bytes']+r['meta'] for r in seq if r['event']=='branch'),
            peak=max(r.get('peak',0) for r in seq))

def decode(tok, *rows):
    action,code=[v['tokens'] for v in rows]
    ended=code[-1]==200010
    return dict(action=tok.decode(action,skip_special_tokens=False),ended=ended,
        text=tok.decode(code[:-1] if ended else code,skip_special_tokens=False))


def regrade(tokpath):
    requests=check()
    tok=Tokenizer.from_str(checked(tokpath,TOKENIZER).decode())
    pack=json.loads(checked(HERE/'receipts/inputs.json',INPUT))
    assert pack==make(tokpath)
    calls,summary=verify(HERE/'receipts/amd',pack)
    cpu=json.loads((HERE/'receipts/control.json').read_text())
    for fresh,old,q in zip(ordinary(requests),cpu,requests,strict=True):
        for f in ('action','text','id'):assert fresh[f]==old[f]
        assert q['id']==old['id']
    rows=[]
    results={}
    for mode in MODES+['per_task','application']:
        usage=[]
        pairs=[]
        for i,q in enumerate(requests):
            if mode=='application':
                v=cpu[i]
                raw=dict(action=v['action'],text=v['text'],ended=bool(v['text']))
            else:
                modes=['find','write'] if mode=='per_task' else [mode]*2
                pair=[calls[m,k,i] for m,k in zip(modes,KINDS,strict=True)]
                raw=decode(tok,*pair)
                usage.extend(pair)
            score=referee.grade(q['id'],**raw)
            score['both']=score['search'] and score['code']
            pairs.append(score)
            rows.append(dict(mode=mode,id=q['id'],**raw,**score))
        t=results[mode]={k:sum(v[k] for v in pairs) for k in pairs[0]}
        if usage:
            t['cold_s']=[round(v['settled']/1000,4) for v in usage if v['firstCall']]
            t['settled_s']=times(v['settled'] for v in usage)
            t['total_s']=round(sum(v['settled'] for v in usage)/1000,4)
            t['bind_ms']=round(median(v['bind'] for v in usage),4)
            t['detach_ms']=round(median(v['detach'] for v in usage),4)
            t['device_bytes']=max(v['extraGpu'] for v in usage)
        else:
            t['total_s']=sum(c['search_ns']+c['code_ns'] for c in cpu)*1e-9
    indexed={(x['mode'],x['id']):x for x in rows}
    regressions=[(q['id'],k) for q in requests for k,m in [('search','middle'),('code','write')]
                 if indexed[m,q['id']][k] and not indexed['passes',q['id']][k]]
    summary['regressions']=regressions
    summary['mechanical']=summary['initial']==summary['committed']==['unit','local']
    summary['joint']=summary['mechanical'] and not regressions and results['passes']['both']==8 and all(
                   v['both']<8 for k,v in results.items() if k!='passes')
    return {'answers.json':rows,'scores.json':dict(results=results,checks=summary)}


if __name__=='__main__':
    if not __debug__: raise SystemExit('Run with checks')
    action=sys.argv[1:]
    if action==['control']:
        out=HERE/'receipts/control.json'
        with out.open('x') as f:
            json.dump(ordinary(check()),f,indent=2)
            f.write('\n')
    elif len(action)==2 and action[0] in ('write','verify'):
        data=regrade(Path(action[1]))
        for name,result in data.items():
            out=HERE/name
            payload=json.dumps(result,indent=2,ensure_ascii=False)+'\n'
            if action[0]=='write':out.write_text(payload)
            else:assert out.read_text()==payload
        for k,v in data['scores.json']['results'].items():print(k,v['search'],v['code'],v['both'])
        print({k:v for k,v in data['scores.json']['checks'].items() if k in ('mechanical','joint','regressions')})
    else:
        raise SystemExit('python3 -B verify.py control | {verify,write} TOKENIZER')
