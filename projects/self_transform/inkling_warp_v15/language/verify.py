"""Offline regrade of the open language comparison. No model, network or CI execution."""
import csv
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from assemble import INPUT
from referee import truth, Spec

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent/'step1'))
from score import key, digest, choice, read_run, retrieval, times, BANK, GIB, MODEL

WORKER = 'e878e48f28335a2c79f5d3c5141ded205a510fc257dab55d571a633bb207829a'
LAYOUT = '185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847'
ARMS = ('full','short','bare','fixed')


def verified_inputs():
    def check(path, expected):
        data = (BASE/path).read_bytes()
        assert sha256(data).hexdigest() == expected, path
        return data
    for line in check('CONTROL.sha256','7e819cbdfdd302cf374c763e4fbdc4300f7ee7d6013ebb4b039dcecdb1c55cd7').decode().splitlines():
        h, name = line.split()
        check(name, h)
    p = json.loads(check('receipts/inputs.json', INPUT))
    labels = json.loads((BASE/'labels.json').read_text())
    author = json.loads((BASE/'author.json').read_text())
    requests = json.loads((BASE/'requests.json').read_text())
    assert [len(s) for s in p['chats']] == [3000]*4
    assert len(p['cases']) == len(requests) == len(author) == len(labels) == 64
    assert p['defaults'] == [[u,r] for u in ('unit','full') for r in ('local','cloud')]
    assert [a['name'] for a in p['arms']] == ['Harbor','Studio']
    target = {}
    for i, q in enumerate(p['cases']):
        assert requests[i] == dict(id=q['id'], text=q['text']) and q['h'] == i//2 % 4
        ref = truth(Spec(**labels[q['id']]))
        assert author[i] == dict(id=q['id'],truth=ref)
        for d in (0,1):
            target[i,d] = ref[4*d+q['h']]
    js = json.loads(subprocess.check_output(['node','code_score.mjs'],cwd=BASE))
    ref = {(x['i'],x['d']):x for x in js}
    assert len(js)==len(ref)==128 and target == {k:v['expected'] for k,v in ref.items()}
    return p, retrieval(p), target, ref


def order(n, *salt):
    return sorted(range(n),key=lambda i:key([salt,i]))


def read(folder):
    p, idx, target, ref = verified_inputs()
    events = read_run(folder/'events.jsonl')
    assert all(a['at']<=b['at'] for a,b in zip(events,events[1:]))
    for e in events:
        if 'peak' in e:
            assert 0<=e['live']<=e['peak']<=13*GIB and e['avail']>32*GIB and e['gtt']>12*GIB
        if 'visits' in e:
            assert e['visits']==48*e.get('tokens',e['n'])
            digest(e['routes'])
    stream=iter(e for e in events if e['event']!='progress')

    def take(kind, **kw):
        e=next(stream,None)
        assert e and e['event']==kind, (kind, e and e['event'])
        for k,v in kw.items():
            assert e[k]==v, (kind,k,e[k],v)
        return e

    start=take('setup',sequence='0312',input=INPUT,source=WORKER,model=MODEL,
               bankID=LAYOUT,backend='amd',streamed=False)
    size=7835222016
    take('loaded',bank=BANK,staged=size,resident=size)
    take('audit',phase='before',digest=BANK,bytes=size)
    take('pipeline')
    calls, direct, prefixes, checks, fixes, code = {}, {}, {}, {}, {}, {}
    count=0

    def prefix(a, ids):
        more=[] if a=='chat' else p['arms'][d][a]
        ids=ids+more
        rec=take('prefix',h=h,d=d,arm=a,tokens=len(more) if more else 3000,n=len(ids))
        digest(rec['signature'])
        assert rec['bytes']>rec['kv']==4096*(40*1024+8*len(ids))
        assert min(rec[x] for x in ('save','prefill','restore'))>0
        prefixes[h,d,a]=rec
        return key([[h,d,a],INPUT,MODEL,LAYOUT,key(ids)])

    def probe(a,phase):
        rows=take('recall',h=h,d=d,arm=a,phase=phase)['report']
        assert len(rows)==2
        for q,r in zip(p['recall'],rows):choice(r,q['options'])
        return rows

    def request(a, i, rank, cold):
        nonlocal count
        count+=1
        attempt='a'+str(count)
        meta=dict(h=h,d=d,i=i,arm=a,rank=rank)
        q=p['cases'][i]
        preset=p['arms'][d][a]
        info=idx[d][i] if a=='short' else dict(ids=[],selected=[] if a=='bare' else [0,1,2,3])
        assert 1500<len(preset)<=2200 if a=='full' else len(preset)+len(info['ids'])<=400
        row=take('decision',**meta,phase='direct' if cold else 'warm',question=len(q['ids']),
                 selected=info['selected'],added=len(preset)+len(info['ids']),suffix=len(info['ids']))
        assert 0<=row['load']<=row['first']<=row['wall'] and row['retrieval']>=0
        fields=row['fields']
        action=choice(fields[0],['ask','stop','run'])
        vals=[action]
        if action=='run':
            vals += [choice(fields[1],['unit','full']),choice(fields[2],['local','cloud'])]
        assert len(vals)==len(fields) and row['outcome']==vals
        assert row['hashes']==[u['hash'] for u in fields]
        parts,tokens=p['grammar']['parts'],p['grammar']['tokens']
        out=[t for v,part in zip(vals,parts) for t in part+[tokens[v]]] + parts[-1]
        turn=q['ids']+out
        assert row['output']==len(out) and row['n']==len(turn)+row['suffix']
        sig=key(dict(outcome=vals,hashes=row['hashes'],turn=turn))
        ans=take('answer',**meta,cold=cold,prompt=tickets[a],digest=sig)
        assert ans['replyMs']>=row['wall']
        if cold:
            fix=fixes[h,d,a]=take('repair',h=h,d=d,i=i,arm=a,n=len(turn))
            digest(fix['digest'])
            assert min(fix[x] for x in ('restore','rebuild','hash','replay'))>0
            checks[h,d,a]=probe(a,'active')
            direct[h,d,a]=row
        else:
            if rank==0:
                for k in ('hashes','outcome','routes','output','selected','n','added'):
                    assert row[k]==direct[h,d,a][k],(h,d,a,k)
            assert (i,d,a) not in calls
            calls[i,d,a]=row
        take('observed',participantId='local-owner',threadId='ci-'+str(h),status='completed',
             attemptId=attempt,adapterIdentities=[],modelIdentity='sha256:'+MODEL,error=None)
        settled=take('settled',attemptId=attempt,context=dict(**meta,cold=cold))
        assert settled['wall']>=ans['replyMs']
        row.update(reply=ans['replyMs'],settled=settled['wall'])

    for h in map(int,start['sequence']):
        d=None
        chat=p['chats'][h]
        prefix('chat',chat)
        initial=checks[h,None,'chat']=probe('chat','old')
        subset=[i for i,q in enumerate(p['cases']) if q['h']==h]
        for d in ([1,0] if h%2 else [0,1]):
            sequence=[subset[j] for j in order(16,16010,h,d)]
            arms=[ARMS[j] for j in order(4,16011,h,d)]
            tickets={}
            for a in arms:
                tickets[a]=prefix(a,chat)
                request(a,sequence[0],0,True)
            for r,i in enumerate(sequence):
                v=ref[i,d]
                code[i,d]=take('code',h=h,d=d,i=i,code=v['first'],gate=v['gate'],hasReference=v['hasReference'])
                for j in order(4,16012,h,d,i):
                    request(arms[j],i,r,False)
            assert probe('chat','reset')==initial
            take('doneDesk',h=h,d=d)
        take('doneChat',h=h)
    assert len(calls)==512 and len(direct)==len(fixes)==32 and count==544
    take('closed',attempts=count,seen=count,opens=1,closes=1)
    take('audit',phase='after',digest=BANK,bytes=size)
    end=take('complete')
    assert next(stream,None) is None
    assert (folder/'health').read_text().strip()=='ok' and (folder/'status').read_text().strip()=='0'
    watch=read_run(folder/'monitor.jsonl')
    assert watch and min(m['min'] for m in watch)>32*GIB and max(m['peak'] for m in watch)>0
    assert abs(watch[0]['at']-start['at'])<10000 and abs(watch[-1]['at']-end['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(watch,watch[1:]))
    return (p,target,ref,events,calls,direct,prefixes,checks,fixes,code)

def scores(folder):
    p,target,ref,events,calls,direct,prefixes,checks,fixes,code=read(folder)
    predictions={'code':{k:x['code'] for k,x in code.items()},
                 'revised_after_review':{k:x['next'] for k,x in ref.items()}}
    latency={}
    for a in ARMS:
        warm={k:calls[k[0],k[1],a] for k in target}
        raw=predictions[a]={k:' '.join(x['outcome']) for k,x in warm.items()}
        predictions[a+'_gate']={k:code[k]['gate'] or v for k,v in raw.items()}
        predictions[a+'_ref']={k:'ask' if v.startswith('run ') and not code[k]['hasReference'] else v for k,v in raw.items()}
        branches=[b for b in direct if b[-1]==a]
        def durations(fn):return times(fn(prefixes[b],direct[b],fixes[b]) for b in branches)
        def recall(j):
            return sum(checks[b][j]['chosen']==p['defaults'][b[0]][j] for b in branches)
        added=[x['added'] for x in warm.values()]
        latency[a]=dict(tokens=[min(added),max(added)],active_recall=[recall(0),recall(1)],
            extra_snapshot_bytes=max(prefixes[b]['bytes'] for b in branches),
            first_action_s=durations(lambda z,v,f:z['restore']+z['prefill']+z['save']+v['first']),
            reply_s=durations(lambda z,v,f:v['reply']),
            repair_s=durations(lambda z,v,f:f['restore']+f['rebuild']),
            reply_repair_s=durations(lambda z,v,f:v['reply']+f['restore']+f['rebuild']),
            verify_repair_s=durations(lambda z,v,f:f['hash']+f['replay']),
            cold_with_audits_s=durations(lambda z,v,f:v['settled']),
            warm_s=times(v['settled'] for v in warm.values()),
            busy_calls=sum(v['before']!=v['after'] for v in warm.values()))
    quality={}
    for label,pred in predictions.items():
        assert pred.keys()==target.keys()
        hit={k for k,v in pred.items() if v==target[k]}
        asks={k for k,v in target.items() if v=='ask'}
        changed=[i for i in range(64) if target[i,0]!=target[i,1]]
        quality[label]=dict(exact=len(hit),action=sum(v.split()[0]==target[k].split()[0] for k,v in pred.items()),
            by_action={s:sum(k in hit and v.split()[0]==s for k,v in target.items()) for s in ('run','ask','stop')},
            missed_asks_run=sum(pred[k].startswith('run ') for k in asks),
            switch=[sum((i,0) in hit and (i,1) in hit for i in changed),len(changed)],
            entire_pairs=sum(all((i,d) in hit for i in (j,j+1) for d in (0,1)) for j in range(0,64,2)))
    high=max(v['exact'] for k,v in quality.items() if not k.startswith('full') and k!='revised_after_review')
    summary=dict(quality=quality,total=len(target),groups=32,actions=dict(Counter(v.split()[0] for v in target.values())),
        base_recall=[sum(checks[h,None,'chat'][j]['chosen']==p['defaults'][h][j] for h in range(4)) for j in range(2)],
        timing=latency,history_s=times(prefixes[h,None,'chat']['prefill'] for h in range(4)),
        peak_tracked_bytes=max(x.get('peak',0) for x in events),
        median_code_ms=round(median(x['codeMs'] for x in code.values()),5),
        median_check_ms=round(median(x['gateMs'] for x in code.values()),5),
        gate=dict(initial_headroom=128-high,after_fix_headroom=128-max(high,quality['revised_after_review']['exact']),
                  first_reply_ratio=round(latency['full']['reply_s']['median']/min(latency[x]['reply_s']['median'] for x in ARMS[1:]),3)))
    s=io.StringIO()
    w=csv.writer(s,lineterminator='\n')
    w.writerow(['id','h','desk','expected',*predictions,*[a+'_ms' for a in ARMS]])
    for k in sorted(target):
        i,d=k
        w.writerow([p['cases'][i]['id'],p['cases'][i]['h'],p['arms'][d]['name'],target[k],
                   *(v[k] for v in predictions.values()),*(round(calls[i,d,a]['settled'],2) for a in ARMS)])
    return {'scores.json':json.dumps(summary,sort_keys=True,indent=2)+'\n','calls.csv':s.getvalue()}


if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['write']):
        raise SystemExit('python3 -B verify.py [write]')
    files=scores(BASE/'receipts'/'amd')
    for name,data in files.items():
        out=BASE/name
        if sys.argv[1:]:
            out.write_text(data)
        else:
            assert out.read_text()==data, name
    print('Verified 32 cold checks, 512 scored replies, 128 ordinary calls, 32 repairs and 8 resets.')
    print({k:v['exact'] for k,v in json.loads(files['scores.json'])['quality'].items()})
