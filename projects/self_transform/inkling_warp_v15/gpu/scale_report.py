"""Validate activity, order, dispatches, identity and quiet reciprocal units."""
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import sys
from report import check,load

HOME=Path(__file__).resolve().parent
ARM=[k+str(n) for n in (2,4,8,16) for k in ('serial','packed')]


def sequence(s):
    for k in ARM:
        yield ('verify',k,0,0)
    for i in range(6):
        order=[ARM[(j+3*i+s)%8] for j in range(8)]
        if i%2:
            order.reverse()
        for f in (i%2,1-i%2):
            yield ('noise','null',i,f)
        for j in (0,1):
            for k in (order[::-1] if j else order):
                for f in (i%2,1-i%2):
                    yield ('pair',k,2*i+(i+j)%2,f)


def stage(path,z):
    events=list(map(json.loads,(path/f'stage{z}.jsonl').read_text().splitlines()))
    orig=load(path.parent/'gpum01',z)['verify',0,'base']
    older=list(map(json.loads,(path.parent/'gpum01'/f'stage{z}.jsonl').read_text().splitlines()))
    check(all(x['stage']==z for x in events) and events[0]['mode']=='measure','stage')
    for k in ('hash','packet','trace','vendor','gpu','arch','node'):
        check(events[0][k]==older[0][k],k)
    def logs(k):
        return [q for q in events if q['event']==k]
    end=events[-1]
    check(end['event']=='complete' and end['peak']<=13*(1<<30) and not logs('guard') and not logs('gpu_error'),'end')
    for r,q in zip([1,2,4,8,16],logs('kernel'),strict=True):
        code=(HOME/('rank1.wgsl' if r==1 else 'packed.wgsl')).read_text().replace('RANKu',str(r)+'u')
        check(q['digest']==sha256(code.encode()).hexdigest() and q['rank']==r and q['factorBytes']==r*48128,'shader')
    for (arm,active),q in zip([(a,b) for a in ARM for b in [True,False]],logs('math'),strict=True):
        check((q['kind'],q['test'])==(arm,active) and (q['peak']>0 and 0<=q['err']<1.e-4 if active else q['err']==q['peak']==0),'math')
    twin,=logs('twin')
    check(twin['kv']>0 and twin['conv']>0,'cache')
    boundaries=logs('boundary')
    check([q['arm'] for q in boundaries]==ARM and len({q['sha'] for q in boundaries})==1,'outputs')
    for q in boundaries:
        check(q['sha']==q['twin'] and q['bytes']==44*2304*4*[2,4,1][z],'identity')
        if z<2:
            check(q['sha']==next(t['sha'] for t in older if t['event']=='boundary' and t['arm']=='base'),'boundary')
    trials={}
    for parts,q in zip(sequence(z),logs('row'),strict=True):
        k,a,i,f=parts
        check(parts==(q['kind'],q['arm'],q['pair'],q['flip']) and parts not in trials,'order')
        mask=''.join(str(((0xa3c6d1e4>>((j+11*i+7*z)%32))&1)^f) for j in range(32))
        check(q['order']==mask and mask.count('1')==16 and q['main']==i%2,'reciprocal')
        n=int(a[6:]) if a.startswith('serial') else int(k!='noise')
        check(q['calls']==[6,36,6][z]*64 and q['hits']==n*q['calls']//2,'dispatch')
        check(q['top']==orig['top'] and q['logitDigest']==orig['logitDigest'],'behavior')
        check(len(q['other'])==len(q['js'])==2 and min(q['other']+q['js'])>=0,'activity')
        check(q['rejected']==0 and q['ramAvailable']>=32*(1<<30) and q['gttFree']>=12*(1<<30),'guard')
        check(len(q['spans'])==32 and all(len(x)==2 and min(x)>0 and all(isinstance(t,int) for t in x)
              for x in q['spans']) and sum(map(sum,q['spans']))<1.e6*q['wall'],'time')
        trials[parts]=q
    return trials,end['peak'],twin['kv']+twin['conv']


def report(path):
    data=[stage(path,s) for s in range(3)]
    def units(a):
        noise=a=='null'
        for i in range(6 if noise else 12):
            rs=[q['noise' if noise else 'pair',a,i,f] for q,_,_ in data for f in [0,1]]
            if not any(sum(r['other']) for r in rs):
                yield rs
    def compare(rs,part):
        s=t=0
        for r in rs:
            for j,(order,times) in enumerate(zip(r['order'],r['spans'])):
                if (part=='prefill' and j) or (part=='decode' and j==0):
                    continue
                x,y=times if order=='0' else times[::-1]
                s+=x
                t+=y
        return s/2.e6,t/2.e6,100*(t/s-1)
    print('# Concurrent rank-one corrections on a fixed physical GPU trace\n')
    null=list(units('null'))
    print(f'Quiet A/A controls {len(null)}/6. Peak tracked bytes {max(v[1] for v in data):,}. '
          f'Largest extra history {max(v[2] for v in data):,} bytes.\n')
    print('| Execution | Commands | Quiet /12 | A ms | B ms | All % | Prefill % | Decode % | Recording delta ms | Low to high with floor % | Decision |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|')
    floor=max((abs(compare(q,'all')[2]) for q in null),default=float('inf'))
    details=[]
    for arm in ARM:
        quiet=list(units(arm))
        n=int(arm[6:]) if arm.startswith('serial') else 1
        stats=[]
        for part in ('all','prefill','decode'):
            values=[compare(q,part) for q in quiet]
            if part=='all':
                delta=sorted(s[2] for s in values)
                stats.extend(median([s[i] for s in values]) if values else float('nan') for i in (0,1))
                details.append(arm+' '+', '.join(f'{d:+.3f}' for d in delta))
            stats.append(median(s[2] for s in values) if values else float('nan'))
        stats.append(median(sum(r['js'][1]-r['js'][0] for r in rs)/2 for rs in quiet) if quiet else float('nan'))
        bound='unavailable'
        status='unresolved'
        if len(null)==6 and len(quiet)==12 and floor<=2:
            low,high=delta[2]-floor,delta[9]+floor
            bound=f'{low:+.3f} to {high:+.3f}'
            status='below 5%' if high<5 else 'test installed' if low>5 else status
        print(f'| {arm} | {1536*n:,} | {len(quiet)} | '+' | '.join(f'{x:.3f}' for x in stats)+f' | {bound} | {status} |')
    print(f'\nMaximum absolute all-block A/A difference {floor:.4f}%. '
          'All quiet all-block differences in percent of A follow.\n')
    for row in details:
        print('- '+row)


if __name__=='__main__':
    report(Path(sys.argv[1]))
