"""Regrade the public records of the final projection control without the accelerator."""
from pathlib import Path
from math import isfinite
import sys
import json
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from paired import read_arm,compare
from chronology import digest,order,packed
from score import score,read


def dependence(events,key):
    """Change only the first answer token, replaying one real GPU fork at a time."""
    counts=dict(flip=0,both_wrong=0,both_right=0,no_label_helps=0,yes_label_helps=0,
                original_first_wrong=0,changed_after_first_fix=0,second_correct_after_fix=0)
    signed=[]
    groups={}
    for (_,job,item),e in zip(order()[320:],events[320:480],strict=True):
        fields=[a['reply']for a in e['answers']]
        first,no,yes=(f['chosen'] for f in fields)
        assert first+(yes if first=='1' else no)==e['voted']
        x,y=key[item]
        signed.append((fields[2]['scores'][1]-fields[2]['scores'][0])-
                      (fields[1]['scores'][1]-fields[1]['scores'][0]))
        counts['flip']+=no!=yes
        counts['both_right']+=no==yes==y
        counts['both_wrong']+=no==yes!=y
        counts['yes_label_helps']+=yes==y!=no
        counts['no_label_helps']+=no==y!=yes
        counts['original_first_wrong']+=x!=first
        counts['changed_after_first_fix']+=x!=first and no!=yes
        counts['second_correct_after_fix']+=(yes if x=='1'else no)==y
        groups[job]=groups.get(job,0)+int(no!=yes)
    assert len(signed)==160 and len(groups)==20 and sum(groups.values())==counts['flip']
    assert counts['flip']==counts['yes_label_helps']+counts['no_label_helps']
    assert counts['flip']+counts['both_right']+counts['both_wrong']==160
    v=sorted(map(abs,signed))
    return dict(**counts,by_job=groups,mean_shift=sum(signed)/160,median_abs=(v[79]+v[80])/2,
                p95_abs=v[151],max_abs=v[-1])


def read_trials(root,mode,truth):
    folder=root/'down'
    common=folder/f'allow-{mode}.json'
    allow=read(common)
    pin=digest(common.read_bytes())
    assert len(allow)==120 and len(set(allow.values()))==120
    practice=[read(folder/f'train-{mode}-{run}.json') for run in ('one','two')]
    replay=[read(folder/f'replay-{mode}-{run}.json') for run in ('one','two')]
    assert practice[0]['labels_sha']==practice[1]['labels_sha']
    assert all(v['manifest']==pin and v['elapsed_ns']>0 for v in practice)
    assert set(replay[0])==set(replay[1])=={f'{family}-{rank}' for family in ('activated','shared') for rank in [2,8,32]}
    with ZipFile(folder/f'trace-{mode}.zip')as z:
        assert z.testzip() is None
        proof=json.loads(z.read('audit.json'))
        assert proof['mode']==mode and proof['original']==480 and proof['repeated']==20
        assert proof['local']['valid'] and proof['local']['changed']==0 and proof['local']['worst_logit']<.005
        assert digest(z.read('events.jsonl'))+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        events=[r for r in map(json.loads,z.read('events.jsonl').splitlines())if r['event']=='fork']
        assert len(events)==500
    ids=[case for _,_,case in order()]
    jobs=sorted({j for _,j,_ in order()})
    base=read_arm(root/'receipts'/'queues',mode)[0]['base']
    assert all(e['voted']==base[ids[e['i']]] for e in events)
    result={}
    used=set()
    for name,a in sorted(replay[0].items()):
        b=replay[1][name]
        assert a['mode']==mode and a['pin']==pin and name==a['method']+'-'+str(a['rank'])
        for run in [a,b]:
            assert run['times_ns']['overall']['n']==160 and run['times_ns']['repeats']['n']==20
            assert run['wall_ns']>=run['times_ns']['overall']['total']>0
        for key,value in a.items():
            if key not in ('times_ns','wall_ns'):assert value==b[key]
        assert set(a['answers'])==set(truth)
        pred=base.copy()
        old=base.copy()
        for case,q in a['answers'].items():
            assert q['original']==base[case]
            p,s=q['scores']
            alt=q['forced_scores']
            assert all(map(isfinite,p+s+alt))
            bit=lambda scores:str(int(scores[1]>scores[0]))
            assert bit(p)+bit(s)==q['answer']
            assert bit(p)+bit(alt)==q['forced']
            if bit(p)==q['original'][0]:assert s==alt
            pred[case]=q['answer']
            old[case]=q['forced']
        stats=score(truth,dict(pred=pred,control=old,base=base))['arms']
        assert stats['base']==a['baseline'] and stats['control']==a['forced'] and stats['pred']==a['scores']
        comparison=compare(base,pred,truth)
        assert comparison==a['comparison'] and comparison['changed_q1']==a['first_changed']
        assert all(length==144+6912*a['rank'] for length in a['bytes_by_job'].values())
        assert sorted(a['bytes_by_job'])==jobs
        train_cost=[]
        rounded=before=0
        for j in jobs:
            file=f'{j}-{name}.bin'
            records=[run['records'][j][file]for run in practice]
            assert file in allow and file not in used
            used.add(file)
            for record in records:
                assert record['total_ns']==record['fit_ns']+record['package_check_ns']
                assert record['bytes']==a['bytes_by_job'][j]
                assert record['late']==(record['total_ns']>60_000_000_000)
            assert records[0]['fits']==records[1]['fits']
            train_cost.append([q['total_ns']for q in records])
            for fit in records[0]['fits']:
                before+=fit['unrounded']['joint_votes']
                rounded+=fit['rounded']['joint_votes']
        peak=max(max(v)for v in train_cost)
        assert 0<=min(before,rounded)<=max(before,rounded)<=640
        result[name]=dict(joint=a['scores']['joint'],first=a['scores']['first'],second=a['scores']['second'],
                          fixed=comparison['gained'],spoiled=comparison['lost'],first_flips=comparison['changed_q1'],
                          different_continuation=sum(old[k]!=pred[k] for k in truth),forced=a['forced']['joint'],
                          jobs_up=comparison['up'],jobs_down=comparison['down'],before_rounding=before,
                          fit_votes=rounded,bytes_per_job=144+6912*a['rank'],peak_train_ns=peak,
                          within_budget=peak<=60_000_000_000,train_total_ns=list(map(sum,zip(*train_cost,strict=True))),
                          host_replay_ns=[run['wall_ns'] for run in (a,b)],
                          total_costs_ns=[{k:w['total'] for k,w in run['times_ns'].items()}for run in (a,b)])
    assert used==set(allow)
    return dict(manifest=pin,allow_bytes=common.stat().st_size,scores=result,
                physical=proof,second_answer=dependence(events,truth),training_process_ns=[q['elapsed_ns']for q in practice],
                baseline=stats['base']['joint'])


def main():
    assert len(sys.argv)>=4
    path,out=map(Path,sys.argv[1:3])
    assert digest(path.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    truth=read(path)
    trials={}
    for mode in sys.argv[3:]:
        assert mode in ('plain','cache') and mode not in trials
        d=trials[mode]=read_trials(ROOT,mode,truth)
        print(mode,'original',d['baseline'])
        for name,q in d['scores'].items():
            print(name,*(q[f]for f in ['joint','first','second','fixed','spoiled','first_flips',
                  'different_continuation','forced','before_rounding','fit_votes']),round(q['peak_train_ns']/1e6,2))
    with out.open('xb')as f:f.write(packed(trials))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    main()
