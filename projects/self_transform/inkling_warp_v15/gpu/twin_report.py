"""Recompute paired full-stage costs with complementary order from raw ticks."""
import json
from pathlib import Path
from statistics import median
import sys
from report import check, load


def stage(path, z):
    cases = [json.loads(s) for s in (path/f'stage{z}.jsonl').read_text().splitlines()]
    orig = load(path.parent/'gpum01', z)['verify', 0, 'base']
    base = [json.loads(s) for s in (path.parent/'gpum01'/f'stage{z}.jsonl').read_text().splitlines()]
    header = cases[0]
    check(all(r['stage']==z for r in cases) and header['mode']=='measure', 'wrong stage')
    for k in ['hash','packet','trace','vendor','gpu','arch','node']:
        check(header[k]==base[0][k],k)
    check(cases[-1]['event']=='complete' and cases[-1]['peak']<=13*(1<<30), 'incomplete')
    check([r['arm'] for r in cases if r['event']=='math' and r['err'] < 1.e-4]==['active','zero'], 'arithmetic')
    twin, = [r for r in cases if r['event']=='twin']
    check(twin['kv']>0 and twin['conv']>0,'empty history')
    gate, = [r for r in cases if r['event']=='boundary']
    check(gate['sha']==gate['twin'] and gate['bytes']==44*2304*4*[2,4,1][z], 'different trajectories')
    if z<2:
        check(gate['sha']==next(r['sha'] for r in base if r['event']=='boundary' and r['arm']=='base'), 'different stage')
    order=[('verify',0,0)]
    for b in range(6):
        js=['noise',b],['pair',2*b+b%2],['pair',2*b+1-b%2]
        order.extend((k,i,f) for k,i in js for f in [b%2,1-b%2])
    records={}
    for r in cases:
        if r['event']!='row':
            continue
        k,i,f=r['kind'],r['pair'],r['flip']
        key=k,i,f
        check(key not in records,'duplicate')
        shift=(11*i+7*z)%32
        mask=''.join(str(((0xa3c6d1e4>>((j+shift)%32))&1)^f) for j in range(32))
        check(mask==r['order'] and mask.count('1')==16 and r['main']==i%2,'wrong order')
        check(len(r['spans'])==32 and all(len(x)==2 and min(x)>0 and all(isinstance(q,int) for q in x)
              for x in r['spans']) and sum(map(sum,r['spans']))<1e6*r['wall'], 'clock')
        check(r['calls']==[6,36,6][z]*64 and r['hits']==(0 if k=='noise' else r['calls']//2), 'dispatch count')
        check(r['logitDigest']==orig['logitDigest'] and r['top']==orig['top'],'behavior')
        check(len(r['other'])==2 and min(r['other'])>=0 and len(r['js'])==2 and min(r['js'])>=0, 'timers')
        check(r['rejected']==0 and r['ramAvailable']>=32*(1<<30) and r['gttFree']>=12*(1<<30),'guard')
        records[key]=r
    check(list(records)==order,'order')
    return records,twin['kv']+twin['conv'],cases[-1]['peak']


def main(path):
    raw = [stage(path,z) for z in range(3)]
    def records(k,i):
        return [part[0][k,i,f] for part in raw for f in range(2)]
    def valid(k,n):
        return [i for i in range(n) if all(sum(r['other'])==0 for r in records(k,i))]
    ns,ps=valid('noise',6),valid('pair',12)
    print('# Two complete stage histories per submission\n')
    print(f'Quiet reciprocal units include {len(ns)}/6 controls and {len(ps)}/12 comparisons. '
          f'Peak tracked buffers reached {max(x[2] for x in raw):,} bytes. '
          f'The extra KV and convolution history occupied {max(x[1] for x in raw):,} bytes.\n')
    print('Times sum three stage measurements in GPU milliseconds per trace, averaged over both orders. '
          'Order-specific rows select the positions where B was first or second, once each across reciprocal traces. '
          'Host recording and GPU execution can overlap.\n')
    if not ns or not ps:
        print('Insufficient control or comparison data.')
        return
    def cost(k,i,kind):
        a=b=0
        for r in records(k,i):
            for j,(o,t) in enumerate(zip(r['order'],r['spans'])):
                if kind=='prefill' and j or kind=='decode' and not j:
                    continue
                if kind=='B first' and o=='0' or kind=='B second' and o=='1':
                    continue
                x,y=t if o=='0' else t[::-1]
                a+=x
                b+=y
        scale=1e6 if kind.startswith('B ') else 2e6
        return a/scale,b/scale,100*(b/a-1)
    print('| GPU blocks | A ms | B ms | Max null % | B/A delta % | Third to tenth % |')
    print('|---|---:|---:|---:|---:|---:|')
    decision='insufficient quiet pairs'
    enough=len(ns)==6 and len(ps)==12
    for kind in ('all','prefill','decode','B first','B second'):
        null=max(abs(cost('noise',i,kind)[2]) for i in ns)
        a,b,d=zip(*(cost('pair',i,kind) for i in ps))
        d=sorted(d)
        interval=f'{d[2]:+.3f} to {d[9]:+.3f}' if enough else 'unavailable'
        print(f'| {kind} | {median(a):.3f} | {median(b):.3f} | {null:.3f} | {median(d):+.3f} | {interval} |')
        if kind=='all' and enough:
            decision=('retire the 5% opportunity for this timed block implementation' if d[9]+null<5 else
                      'proceed to an installed comparison' if d[2]-null>5 else 'unresolved at the observed noise level')
    h=[sum(r['js'][1]-r['js'][0] for r in records('pair',i))/2 for i in ps]
    print(f'\nMedian incremental host recording time for 1,536 dispatches was {median(h):.3f} ms.\n')
    print(f'Frozen decision — {decision}.\n')
    for k,idx in [('noise',ns),('pair',ps)]:
        print(f'All {k} contrasts in percentage points of baseline time were '+
              ', '.join(f'{cost(k,i,"all")[2]:+.3f}' for i in idx)+'.\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
