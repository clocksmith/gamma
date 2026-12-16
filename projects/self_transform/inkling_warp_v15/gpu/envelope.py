"""Price an oracle that can keep any subset of the three prefixes for a recurring panel."""
from fractions import Fraction as F
from contextlib import redirect_stdout
from itertools import combinations
from io import StringIO
import sys
from partition_report import report,RAW,ARMS,read,load
from session_cost import only,training
from choice import compare


def knots(fixed):
    points={1}
    for (a,b),(c,d) in combinations(fixed.values(),2):
        if b!=d:
            z=(c-a)/(b-d)
            points.update(k for k in (int(z),int(z)+1) if k>=1)
    return [*sorted(points),None]


def best(setup,samples):
    fixed={a:(setup[a],sum(samples[a])) for a in samples}
    grid=knots(fixed)
    def cost(t,n):
        h,s=t
        return s if n is None else h+s*n
    winner=(F(0),(),1)
    for size in range(2,len(samples)+1):
        for sub in combinations(samples,size):
            head=sum(setup[a] for a in sub)
            slope=sum(map(min,zip(*(samples[a] for a in sub),strict=True)))
            for n in grid:
                ratio=cost((head,slope),n)/min(cost(u,n) for u in fixed.values())
                if 1-ratio>winner[0]:
                    winner=(1-ratio,sub,n)
    return winner


def price(label):
    assert __debug__ and not label.endswith('check')
    with redirect_stdout(StringIO()):report(label)
    print('# How much could switching programs still save on one fixed expert layout?')
    events=load(RAW/label/'events.jsonl')
    scores={a:read(RAW/f'{label}_{a}.score.json')['totals']['pass_native'] for a in ARMS}
    if min(scores.values())<16:
        print('\nThe policies did not all meet the quality requirement. No matched comparison.')
        return
    work={(x['arm'],x['index'],x['round']):x for x in events if x['event']=='serve'}
    assert len(work)==96
    peer=sum(sum(v['other']) for v in work.values())/1e6
    def matrix(key,r):
        return [[work[a,i,r][key] for a in ARMS] for i in range(16)]
    orders=[matrix('wall',r) for r in range(2)]
    mean=[[(x+y)/2 for x,y in zip(u,v,strict=True)] for u,v in zip(*orders,strict=True)]
    print('\n| Pick on | Measure on | Fixed | Fixed s | Best choice s | Saved % |')
    print('|---|---|---|---:|---:|---:|')
    noisy=peer>0
    for source,target,x,y in [('Both','Both',mean,mean),('First','Second',*orders),
                              ('Second','First',*orders[::-1]),('Length','Both',matrix('count',0),mean)]:
        a,b,c,s,_=compare(x,y)
        if source!='Length' and s<5:noisy=True
        print(f'| {source} | {target} | {a} | {b:.3f} | {c:.3f} | {s:+.3f} |')
    sample={a:[sum(F(str(work[a,i,r]['wall'])) for r in range(2))/2000 for i in range(16)] for a in ARMS}
    prep={}
    prior,search=training(events)
    print('\n| Method | History B | Prepare s | Updates s | Named search s | Serve 16 s |')
    print('|---|---:|---:|---:|---:|---:|')
    for a in ARMS:
        p=only(events,'prefix',a)
        prep[a]=(F(str(p['ms']))+F(str(p['save'])))/1000
        print(f"| {a} | {p['size']+p['meta']:,} | {float(prep[a]):.3f} | {prior[a]:.3f} | {search[a]:.3f} | {float(sum(sample[a])):.3f} |")
    print('\n| One-time cost | Best subset | Panels | Optimistic saving over best fixed % |')
    print('|---|---|---|---:|')
    z=dict.fromkeys(ARMS,0)
    for label,cache,bill in [('Warm',z,z),('Prepare',prep,z),('Plus updates',prep,prior),('Plus search',prep,search)]:
        setup={a:cache[a]+F(str(bill[a])) for a in ARMS}
        gain,sub,n=best(setup,sample)
        print(f"| {label} | {', '.join(sub) or 'fixed'} | {n if n else 'limit'} | {float(100*gain):.3f} |")
    print(f'\nOther recorded GPU engine time {peer:.3f} ms. The bound omits common setup and the cost of predicting a choice.')
    print('Stop a speed selector for this panel.' if noisy else 'Check the selector on new tasks before proceeding.')


if __name__=='__main__':
    price(sys.argv[1])
