"""Rebuild reversed labels from public training feedback. Never use later answers in the worker."""
from pathlib import Path
import sys
import json
import argparse
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/'branch')]
from build import transform,decision,short,sha,replace
from chronology import packed,order
from correct import corrected
from verify import FILES
from records import check
from score import read


def env():
    # Keep the same stream verifier. The input, its digest and expected logits have changed.
    # It must match itself on reruns. Cross-order agreement is a measured quantity.
    text=corrected().decode()
    text=replace(text,"x['peak']<=13*GIB","x['peak']<=13*GIB+7835222016")
    text=replace(text,'resident=7835222016,staged=7835222016','resident=15670444032,staged=0')
    text=replace(text,'bytes=7835222016','bytes=15670444032',3)
    text=replace(text,"raw=(root/'queues/cache.json').read_bytes()","raw=root")
    text=replace(text,"assert digest(raw)==INPUT","assert digest(raw)==FILES[2]")
    # Omit just the old cross-implementation comparisons and grading of raw order.
    block=text[text.index("    if not quick:\n        out.update(compare(root,full))"):text.index("    return out\n")]
    assert 'buffer_target' in block and 'scores' in block and block.count('assert')==1
    text=replace(text,block,'')
    e=dict(__file__=str(ROOT/'branch/check.py'),__name__='reversed_stream')
    exec(compile(text,e['__file__'],'exec'),e)
    def pins(name):
        return {k:h for h,k in (l.split() for l in (HERE/name).read_text().splitlines())}
    a,b=pins('smoke.sha256'),pins('cache.sha256')
    e['WORKER']=b['worker/doppler/closure.sha256']
    assert e['WORKER']==a['worker/doppler/closure.sha256']
    e['FILES']=(a['inputs.json'],None,b['inputs.json'],None)
    return e


def validate(run,token,quick,private):
    check(run)
    e=env()
    base=(ROOT/'receipts/queues/cache.json').read_bytes()
    assert sha(base)==FILES[2]
    mirror=transform(base,token)
    report=e['verify'](mirror,run,quick,private,None)
    tape=e['load'](run/'events.jsonl')
    assert tape[0]['limit']==13*2**30+7835222016 and tape[0]['backend']=='amd'
    assert tape[0]['maxBinding']>=679477248
    ops=[x.get('stored',x) for x in tape if x.get('stored') or 'visits' in x]
    assert len(ops)==(15 if quick else 823)
    for q in ops:
        assert q['upload']==0 and q['dispatchGroups']%48==0
        assert 0<q['dispatchGroups']<=q['visits']==48*q['n']
    report['tokens']=sum(q['n'] for q in ops)
    pick=(HERE/'choice.json').read_bytes()
    assert decision(ROOT/'resident/direct-history.zip',base)==pick
    orig=json.loads(short(base) if quick else base)
    new=json.loads(short(mirror) if quick else mirror)
    assert orig['feedback']==[s[::-1] for s in new['feedback']]
    assert len(new['cases'])==len(orig['cases'])
    for x,y in zip(orig['cases'],new['cases'],strict=True):
        a,b=x['text'].split('\nItem: ',1)
        title,left,right=a.split('\n')
        assert y==dict(x,text=title+'\n1. '+right[3:]+'\n2. '+left[3:]+'\nItem: '+b)
    assert max(report['adaptation_subset_ms'].values())<=60000
    return report


def observations(file):
    with ZipFile(file) as z:
        raw=z.read('events.jsonl')
        assert sha(raw)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        assert z.read('health').strip()==b'ok' and z.read('status').strip()==b'0'
    tape=[json.loads(s) for s in raw.splitlines()]
    rows=[x for x in tape if x['event']=='predicted' and not x['repeat']]
    assert len(rows)==480 and all(x['i']==i for i,x in enumerate(rows))
    return rows


def totals(pred,target,jobs):
    assert len(pred)==len(jobs)==len(target)
    cases={k:[i for i,j in enumerate(jobs) if j==k]for k in sorted(set(jobs))}
    def count(ii):
        return [sum(pred[i][j]==target[i][j] for i in ii) for j in [0,1]]+[sum(pred[i]==target[i] for i in ii)]
    return dict(by_job={k:count(v) for k,v in cases.items()},all=count(range(len(pred))))


def grade(file,truth):
    source=json.loads((ROOT/'receipts/queues/cache.json').read_bytes())
    a=observations(ROOT/'resident/direct-history.zip')
    b=observations(file)
    assert sha(truth.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    key=read(truth)
    values=source['feedback']+[key[i] for _,_,i in order()[320:]]
    assert len(key)==160 and len(values)==480 and set(values)=={'00','01','10','11'}
    choice=json.loads((HERE/'choice.json').read_bytes())
    reverse=sorted(j for j,c in choice.items() if c['reverse'])
    result={'reverse':reverse}
    for title,lo,hi in [('early',0,320),('late',320,480),('complete',0,480)]:
        jobs=[r['job']for r in a[lo:hi]]
        target=values[lo:hi]
        assert jobs==[r['job']for r in b[lo:hi]]
        votes={}
        for label,c in [('original',a),('reverse',b)]:
            rows=c[lo:hi]
            for k,data in [('', [''.join(f['chosen']for f in r['fields']) for r in rows]),
                           ('_small',[r['proposed']['small']['prediction']for r in rows])]:
                votes[label+k]=[s[::-1]if label=='reverse'else s for s in data]
        first,last=votes['original'],votes['reverse']
        assert all(bit in ['00','10','01','11'] for bit in first+last)
        votes['selected']=[last[i] if lo+i>=320 and j in reverse else first[i] for i,j in enumerate(jobs)]
        votes['earlier']=[x[0]+y[1] for x,y in zip(first,last)]
        votes['later']=[y[0]+x[1] for x,y in zip(first,last)]
        stats={v:totals(s,target,jobs) for v,s in votes.items()}
        one,two=stats['original'],stats['reverse']
        x,y,_=one['all']
        w,z,_=two['all']
        D=y-x
        E=w-z
        assert (D+E)==sum(stats['later']['all'][:2])-sum(stats['earlier']['all'][:2])
        def diff(p,q):
            d=[q['by_job'][k][2]-s[2]for k,s in p['by_job'].items()]
            return dict(up=sum(t>0 for t in d),down=sum(t<0 for t in d),tied=d.count(0))
        def pair(s):
            rows=list(zip(first,s,target))
            return dict(fixed=sum(i!=k==j for i,j,k in rows),lost=sum(i==k!=j for i,j,k in rows))
        for k,p in stats.items():
            p.update(diff(one,p),**pair(votes[k]))
            assert p['fixed']-p['lost']==p['all'][2]-one['all'][2]
        ceiling=sum(all(v in (s[i],r[i])for i,v in enumerate(t))for t,s,r in zip(target,first,last))
        individual={j:(two['by_job'][j][0]-one['by_job'][j][0]+one['by_job'][j][1]-two['by_job'][j][1])/2
                    for j in one['by_job']}
        assert sum(individual.values())==(D+E)/2
        result[title]=dict(scores=stats,D=D,E=E,position=(D+E)/2,identity=(D-E)/2,
             by_job_position=individual,both_order_agree=sum(x==y for x,y in zip(first,last)),oracle=ceiling,
             gains_per_question=[w-x,y-z])
    assert result['early']['scores']['original']['all']==[271,285,243]
    assert result['late']['scores']['original']['all']==[136,151,128]
    result['later_effect']=all(result[k]['position']>0 for k in ['early','late']) and min(result['late']['gains_per_question'])>0
    result['advance']=result['late']['scores']['selected']['all'][2]>=136
    return result


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable checks')
    p=argparse.ArgumentParser()
    p.add_argument('src',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('token_or_key',type=Path)
    p.add_argument('--small',action='store_true')
    p.add_argument('--raw',action='store_true')
    p.add_argument('--grade',action='store_true')
    a=p.parse_args()
    if a.grade:
        assert not a.small and not a.raw
        r=grade(a.src,a.token_or_key)
        print(r['later_effect'],r['advance'],r['late']['scores']['selected']['all'])
    else:
        r=validate(a.src,a.token_or_key,a.small,a.raw)
        print(r['attempts'],r['elapsed'],r['tokens'],r['after_learning'])
    with a.dest.open('xb') as f:f.write(packed(r))
