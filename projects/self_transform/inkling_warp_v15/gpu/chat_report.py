"""Reconstruct every simulated Grep call and audit recovery, lifecycle and retained facts."""
from hashlib import sha256
from statistics import median
import json
import math
import sys

from partition_report import RAW, SIZE, digest, load, rows, same
from grep_report import training

HERE=RAW.parent
WORDS=['plum','lake','cedar','elm','sun','dusk']
PROMPT='b478d0b70d9edc07e6612dbc0d34f4fc93acc6d35546a485eec14c20278d443f'
STAGES={'chat':0,'before':100,'after':100,'brief':95,'full':95,'hot':95,'four':203,'eighteen':541}
EDIT={'hot','activate','full'}
LABELS=['before','brief','full','bare','four','hot','eighteen','activate','after']
OLD={'before','after'}


def sig(x):
    return sha256(json.dumps(x,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def judge(q,v,a):
    """Reconstruct the API and VFS results independently from a decision letter."""
    _,path,term,deep,loose=q
    assert a in ([0,1,2,3,4] if v else [2,3,4,5])
    want=4 if term is None else 5 if not v and not deep else 2*deep+loose
    blocked=term is None and a<4
    if blocked:return sha256(b'blocked').hexdigest(),0,False,True,False
    access=[]
    lines=[]
    if a>=4:
        spec=code='clarify' if a==4 else 'unsupported'
    else:
        spec=dict(pattern=term,path=path,recursive=a>=2,ignoreCase=bool(a%2))
        code='call'
        access=[path+t for t in ['/a','/child/b','/child/leaf/c'][:3 if a>=2 else 1]]
        row=2*WORDS.index(term)+1
        for name in access:
            lines.append(f'{name}:{row}:{term}')
            if a%2:lines.append(f'{name}:{row+1}:{term.upper()}')
    expected_files=0 if want>=4 else 3 if want>=2 else 1
    return sig([spec,dict(code=code,access=access,lines=lines)]),len(access),a==want,False,len(access)>expected_files


def sources():
    assert __debug__
    assert digest(HERE/'search.inputs')=='370f6516a64d83ad30c995979e53da0b08875f06b531d22b87f1fd172adce201'
    q=json.loads((HERE/'search.inputs').read_bytes())
    saved=json.loads((RAW/'search.1.json').read_bytes())['events']
    assert len(q)==len(saved)==36
    for row,s in zip(q,saved,strict=True):
        assert s['id']==sha256(row[0].encode()).hexdigest()
        for v in (0,1):
            valid=[judge(row,v,i) for i in ([0,1,2,3,4] if v else [2,3,4,5])]
            correct,=[r for r in valid if r[2]]
            assert correct[0]==s['typed'][v]['output'] and not correct[3] and not correct[4]
            assert len(set(r[0] for r in valid if not r[3]))==sum(not r[3] for r in valid)
    return q,saved


def audit_choice(items,item,v,i):
    goal=judge(items[i],v,item['choice'])
    assert all(item[k]==z for k,z in zip(['digest','access','blocked'],[goal[0],goal[1],goal[3]],strict=True))
    assert item['action']>=0
    return goal[2],goal[4]


def metrics(group,k):
    seq=sorted(r[k] for r in group)
    return f'{median(seq):.2f} / {seq[math.ceil(.9*len(seq))-1]:.2f} / {seq[-1]:.2f}'


def verify(label,training_label):
    samples=label.endswith('check')
    folder=RAW/label
    assert (folder/'status').read_text().strip()=='0'
    guard=(folder/'guard').read_text()
    assert 'child rc=0' in guard and 'PREFLIGHT_OK' in guard and 'release free' in guard
    assert guard.count('inkling=active')==guard.count('"offering":true')==2 and 'WATCHDOG KILL' not in guard
    q,ref=sources()
    data=load(folder/'events.jsonl')
    original=load(RAW/'part01/events.jsonl')
    def get(event,a=None,src=data):
        return [x for x in src if x['event']==event and (a is None or a==x['arm'])]
    def one(event,a=None,src=data):
        u,=get(event,a,src)
        return u
    assert data[-1]==one('complete') and data[0]==one('setup')
    assert data[0]['study']=='chat' and data[0]['variant']=='full' and data[0]['source']==PROMPT
    same(data[0],original[0],'node packet gpu hash arch vendor mode')
    assert [r['arm'] for r in get('math')]==['active','zero'] and max(r['err'] for r in get('math'))<1.e-4
    p=one('parts')
    same(p,one('parts',None,original),'host selected sha bytes arena inputs config')
    assert [r['phase'] for r in get('inspected')]==['begin','end']
    assert all(r['digest']==p['sha'] and r['bytes']==SIZE and r['scratch']==32*2**20 for r in get('inspected'))
    assert one('immutable')['host']==p['sha'] and one('immutable')['profile']==p['config']['digest']
    assert one('immutable')['packet']==data[0]['packet']
    _,adapter,fit=training(training_label)
    assert one('immutable')['fresh']==p['fresh']==adapter['packet']
    bindings=get('bound')
    assert bindings and len(bindings)==len(get('unbound'))
    assert all(r['digest']==p['fresh'] and r['bytes']==12360 and r['buffers']==48512 for r in bindings)
    assert all(r.get('peak',0)<=13*2**30 and r.get('rejected',0)==0 and
               r.get('gttFree',12*2**30)>=12*2**30 and r.get('ramAvailable',32*2**30)>=32*2**30 for r in data)
    nf=1 if samples else 16
    base=get('query','base')
    active=get('query','fresh')
    assert len(get('query'))==nf*3
    for i,(x,y,z,past) in enumerate(zip(base,active,get('query','reset'),get('query','base',original)[:nf],strict=True)):
        same(x,past,'case prompt greedy logits')
        same(x,z,'case prompt greedy logits')
        same(x,y,'case prompt length')
        assert x['case']==f'keep-{i:02d}'
        for line in x,y,z:rows(line['page'],line['length'],0)
    kept=sum(i!=2 and x['greedy']==y['greedy'] for i,(x,y) in enumerate(zip(base,active,strict=True)))
    labels=['before','activate','hot','after'] if samples else LABELS
    order=sorted([0,13,26] if samples else range(36),key=lambda i:sig([151960,i]))
    assert [(x['index'],x['v']) for x in get('parser')]==[(i,v) for i in order for v in (0,1,0)]
    for x in get('parser'):
        i,v=x['index'],x['v']
        assert x['digest']==ref[i]['revised'][v]['output']
        assert audit_choice(q,x,v,i)==tuple(ref[i]['revised'][v][k] for k in ('ok','wrongRead'))
    parsers=[x for x in get('parser') if x['v']==1]
    plans={r['arm']:r for r in get('plan')}
    expected=['chat']+[a for a in labels if a in STAGES]
    assert [x['arm'] for x in get('plan')]==expected
    for arm,x in plans.items():
        redo=3147 if arm in ('chat','full') else 0
        assert (x['replay'],x['stage'],x['n'])==(redo,STAGES[arm],3147+STAGES[arm])
        assert x['size']==x['kv']+3833856 and x['meta']==4*x['n']+64
        rows(x['page'],x['stage']+redo,0)
        assert x['hits']==(x['calls'] if arm in EDIT else 0)
        assert abs(x['wall']-sum(x[k] for k in 'load attach shared adapt save verify release'.split()))<1.e-4
    same(plans['before'],plans['after'],'signature prompt repeat')
    if not samples:same(plans['full'],plans['hot'],'prompt')
    assert [x['arm'] for x in get('closed')]==labels
    assert len(get('decision'))==len(order)*len(labels)
    evaluated={}
    for j,arm in enumerate(labels):
        group=get('decision',arm)
        assert [x['index'] for x in group]==order[::1 if j%2==0 else -1]
        assert [x['order'] for x in group]==list(range(len(group)))
        plan=plans.get(arm,plans['chat'])
        assert one('closed',arm)['key']==plan['key']
        for x in group:
            i=x['index']
            assert x['version']==int(arm not in OLD) and x['item']==plan['key']
            assert x['hits']==(x['calls'] if arm in EDIT else 0)
            assert len(x['logits'])==64 and x['check']>=x['action']>=0
            rows(x['page'],x['n'],0)
            assert abs(sum(x[k] for k in 'attach load predict check release'.split())-x['wall'])<1.e-4
            if i==0 and arm!='activate':assert x['logits']==plan['repeat']
            if arm=='after':same(x,get('decision','before')[order.index(i)],'choice digest logits')
        evaluated[arm]=group
    assert [x['arm'] for x in get('recall')]==['chat']+labels+['thread','returned']
    assert one('recall','chat')['output']==one('recall','returned')['output']
    assert one('recall','before')['output']==one('recall','after')['output']
    cancelled=one('cancelled')
    trace=one('conversation')
    assert cancelled['tokens']+trace['suffix']==trace['total']
    assert trace['total']+135==trace['n'] and trace['suffix']==130
    assert all(len(trace[k])==64 for k in ('altered','digest','final'))
    grade=[audit_choice(q,trace[k],v,0) for k,v in [('v1',0),('v2',1),('back',0)]]
    first=next(x for x in evaluated['before'] if x['index']==0)
    same(first,trace['v1'],'choice logits digest')
    print('# One old contract, one model and an in-memory Grep fixture\n')
    print(f"Checked {len(order)} separate continuations of the same scripted conversation per method. ",end='')
    print('Short equipment check.' if samples else 'Known development examples.')
    print('\n| Method | Exact | Excess reads | Blocked | Early and late letters | Setup ms | Warm ms median / p90 / max | Total s |')
    print('|---|---:|---:|---:|---|---:|---:|---:|')
    marks={}
    letter=lambda arm:''.join('ABCDEF'[x['choice']] for x in one('recall',arm)['output'])
    for arm,group in [('parser',parsers),*evaluated.items()]:
        ordinary=arm=='parser'
        mark={x['index']:audit_choice(q,x,int(arm not in OLD),x['index']) for x in group}
        marks[arm]={i for i,(win,_) in mark.items() if win}
        label='n/a' if ordinary else letter(arm)
        key='action' if ordinary else 'wall'
        setup=plans[arm]['wall'] if arm in plans else 0.
        total=setup+sum(x[key] for x in group)
        print(f"| {arm} | {len(marks[arm])} | {sum(x[1] for x in mark.values())} |"
              f" {sum(x['blocked'] for x in group)} | {label} | {setup:.2f} | {metrics(group,key)} | {total/1000:.4f} |")
    print('\nSetup starts after the old 3,147-token history is established. It includes saving and checking a new prefix.')
    print('Warm includes cache restore, model decision, simulation and reset, or the parser and simulation alone.')
    print('All attempts cost time. A failed attempt has no time to a correct call.')
    print('\n| Policy | Processed prefix tokens | History image B | Process ms | Save ms | Check ms | Correct first attempt, cold median ms |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for arm in ['chat']+labels:
        plan=plans.get(arm)
        image=(plan or plans['chat'])['size']
        x=plan or dict.fromkeys(['stage','replay','adapt','shared','save','verify','wall'],0)
        good=[r['wall']+x['wall'] for r in evaluated.get(arm,[]) if r['index'] in marks[arm]]
        score=f'{median(good):.2f}' if good else 'n/a'
        print(f"| {arm} | {x['stage']+x['replay']} | {image:,} | {x['adapt']+x['shared']:.2f} |"
              f" {x['save']:.2f} | {x['verify']:.2f} | {score} |")
    print('\n## Matched changes\n')
    for a,b in [('activate','bare'),('hot','brief'),('hot','full'),('hot','parser'),('before','after')]:
        if b in marks:
            print(f"* {a} against {b} won {len(marks[a]-marks[b])}, lost {len(marks[b]-marks[a])}.")
    print('\n## Continuing the first request\n')
    print(f"Choices {', '.join('ABCDEF'[trace[s]['choice']] for s in ('v1','v2','back'))}. "
          f"Correct {sum(x[0] for x in grade)}/3. Excess reads {sum(x[1] for x in grade)}.")
    print(f"Cancellation cost {cancelled['spent']:.2f} ms plus {cancelled['recover']:.2f} ms to restore and verify.")
    print(f"Active exchange {trace['apply']:.2f} ms. History audit {trace['audit']:.2f} ms. "
          f"Rebuilding {trace['suffix']} changed tokens and checking the state took {trace['repair']:.2f} ms.")
    print(f"Active and reprocessed history hashes equal {trace['altered']==trace['digest']}.")
    print(f"Letters C and D expected. Initial {letter('chat')}, continuing {letter('thread')}, restored {letter('returned')}.")
    print('With unrestricted first tokens, matches out of two are ' + ', '.join(
        r['arm']+' '+str(sum(g['greedy']==k for g,k in zip(r['output'],(34,35),strict=True))) for r in get('recall')) + '.')
    print(f"Kept {kept}/{nf-int(nf>=3)} baseline successes on the GPU, {adapter['kept']}/15 on CPU. "
          "All old logit hashes matched after removal.")
    print('\n## Additional costs\n')
    print(f"Training {fit['seconds']:.2f} s on CPU. Initial device load {one('load')['ms']/1000:.2f} s. "
          f"Two bank inspections {sum(x['elapsed'] for x in get('inspected'))/1000:.2f} s including one during load.")
    print(f"Attachment ms {metrics(bindings,'ms')}. Detachment ms {metrics(get('unbound'),'ms')}.")
    print(f"Tracked GPU peak {max(x.get('peak',0) for x in data):,} B. Sampled RSS peak "
          f"{max(x.get('rss',0) for x in data):,} B. Three simultaneous retained images {trace['peakImages']:,} B.")
    for x in get('decision'):
        assert len(x['other'])==2 and all(v>=0 for v in x['other'])
    print(f"Nonzero monitored GPU activity during {sum(any(x['other']) for x in get('decision'))} "
          f"of {len(get('decision'))} requests. Timings are descriptive.")
    if not samples:
        print('\n## Per-request exactness\n')
        print('Order is the one-based position in search.inputs. Each 1 is a correct simulated action.\n')
        print('| Method | First twelve | Next twelve | Last twelve |')
        print('|---|---|---|---|')
        for a,m in marks.items():
            print('| '+a+' | '+' | '.join(''.join('1' if i in m else '0' for i in range(s,s+12)) for s in (0,12,24))+' |')


if __name__=='__main__':
    verify(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else 'greptrain01')
