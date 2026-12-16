"""Price the best fixed and per-request choices using both recorded orders."""
from contextlib import redirect_stdout
from io import StringIO
import sys
from warm_report import ARMS, RAW, load, read, report


def compare(train,test):
    fixed=min(range(3),key=lambda k:sum(row[k] for row in test))
    total=sum(row[fixed] for row in test)
    used=[min(range(3),key=cost.__getitem__) for cost in train]
    cost=sum(row[k] for row,k in zip(test,used,strict=True))
    assert total>0
    return ARMS[fixed],total/1000,cost/1000,100*(1-cost/total),[used.count(i) for i in range(3)]


def main(label):
    assert not label.endswith('check')
    with redirect_stdout(StringIO()):report(label)
    events=load(RAW/label/'events.jsonl')
    rows={(r['arm'],r['index'],r['round']):r for r in events if r['event']=='serve'}
    assert len(rows)==96
    print('# Per-request choice on the three warm programs\n')
    if any(read(RAW/f'{label}_{a}.score.json')['totals']['pass_native']!=16 for a in ARMS):
        print('No matched comparison. Some answers failed.')
        return
    rounds=[[[rows[a,i,r]['wall'] for a in ARMS] for i in range(16)] for r in range(2)]
    mean=[[(x+y)/2 for x,y in zip(u,v,strict=True)] for u,v in zip(*rounds,strict=True)]
    tokens=[[rows[a,i,0]['count'] for a in ARMS] for i in range(16)]
    stop=any(sum(v['other'])>0 for v in rows.values())
    print('| Choose on | Score on | Fixed | Fixed s | Choice s | Saving % | Timed | Fresh | Shots |')
    print('|---|---|---|---:|---:|---:|---:|---:|---:|')
    for left,right,x,y in [('Mean','Mean',mean,mean),('First','Second',*rounds),
                           ('Second','First',*rounds[::-1]),('Length','Mean',tokens,mean)]:
        arm,b,c,s,(i,j,k)=compare(x,y)
        print(f'| {left} | {right} | {arm} | {b:.3f} | {c:.3f} | {s:+.3f} | {i} | {j} | {k} |')
        if left!='Length' and s<5:stop=True
    print('\n'+('Stop with this menu.' if stop else 'Check on new workloads before pursuing a chooser.'))


if __name__=='__main__':
    main(sys.argv[1])
