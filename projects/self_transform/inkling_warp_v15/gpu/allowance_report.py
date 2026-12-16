"""Compare packet estimates to the best mixture of ordinary widths on the full request."""
from itertools import combinations
from fractions import Fraction
import json
from pathlib import Path
import sys


def envelope(rows,index,target):
    # Minimum bytes attaining at least the requested proxy with a single random width per request.
    best=min(r[0] for r in rows if r[index]>=target)
    for x,y in combinations(rows,2):
        if x[index]<target<y[index]:
            p=Fraction(target-x[index],y[index]-x[index])
            best=min(best,x[0]+p*(y[0]-x[0]))
    return float(best)


def report(label):
    root=Path('receipts')
    source=json.loads((root/f'{label}.memo.json').read_bytes())
    cases=json.loads((root/f'{label}.allowance.json').read_bytes())
    keys=['4','5','6','7','8','12','13','14','22','23','24']
    for old,x in zip(source,cases,strict=True):
        assert (x['arm'],x['j'],x['orders'])==(old['arm'],old['index'],old['route'])
        z=x['selection']
        assert list(z)==keys and z['8']['total']==old['reference'] and z['6']['total']==old['score']['first6']['charge']
        n=(old['count']-1)*12
        for k,r in z.items():
            assert r['total']>0 and 4*n<=r['kept']<=8*n and 26*n<=r['rank']<=36*n
            assert 36*n-r['rank']>=8*n-r['kept']
            if int(k)<10:
                d=int(k)
                assert (r['kept'],r['rank'])==(n*d,n*d*(17-d)//2) and r['mask'] is None
        for k in ('1','2'):
            assert len({z[k+j]['mask'] for j in '234'})==1
            for a,b in [('2','3'),('3','4')]:
                assert z[k+a]['kept']<=z[k+b]['kept'] and z[k+a]['rank']<=z[k+b]['rank']
    print('# Does keeping frequently selected experts improve the traffic frontier?\n')
    print('| Program | Rule | GB | Mean width | Rank points | Saving vs count | Saving vs rank |')
    print('|---|---|---:|---:|---:|---:|---:|')
    results={}
    for arm in ('fresh','timed','shots'):
        xs=[x['selection'] for x in cases if x['arm']==arm]
        assert len(xs)==8 and len({x['13']['mask'] for x in xs})==1 and len({x['23']['mask'] for x in xs})==1
        data={k:tuple(sum(x[k][p] for x in xs) for p in ('total','kept','rank')) for k in keys}
        steps=data['8'][1]//8
        uniform=list(data.values())[:5]
        for k,(b,n,r) in data.items():
            per=100*(1-b/envelope(uniform,1,n))
            weight=100*(1-b/envelope(uniform,2,r))
            rule=k if int(k)<10 else ('own ' if k[0]=='1' else 'swap ')+k[1]
            print(f'| {arm} | {rule} | {b/1.e9:.3f} | {n/steps:.3f} | {r/steps:.3f} | {per:.2f}% | {weight:.2f}% |')
            results[arm,k]=(per,weight,n/steps,b)
    def pass_at(k):
        return all(min(results[a,k][:2])>=5 and results[a,k][2]>=5 and
                   results[a,k][3]<=.9*results[a,'8'][3] for a in ['fresh','timed'])
    qualify=next((k for k in ['13','12','14'] if pass_at(k)),None)
    print()
    if qualify:
        print('Qualified for a quality screen with allowance '+qualify[1]+'.')
        print('Swapping profiles also qualified at this setting.' if pass_at('2'+qualify[1]) else 'Swapping profiles missed at this setting.')
    else:
        print('No allowance passed both comparisons on both compact arms.')
    print('\nGB are aggregate simulated uploads, including the original index transfer. Width and rank count decode only. No generation was changed.')


if __name__=='__main__':
    report(sys.argv[1])
