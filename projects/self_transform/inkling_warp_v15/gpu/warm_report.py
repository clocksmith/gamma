"""Verify mirrored GPU sessions from public digests, receipts and independent grades."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from recount import read, digest, RAW, ST14
from page_report import load

ARMS=('timed','fresh','shots')


def order(n,label):
    def h(i):
        return sha256(json.dumps([151961,label,i],separators=(',',':')).encode()).hexdigest()
    return sorted(range(n),key=h)


def sequence(check):
    for r in range(1 if check else 2):
        sign=1-2*r
        for i in order(1 if check else 16,'cases')[::sign]:
            for j,k in enumerate(order(3,i)[::sign]):
                yield r,i,j,ARMS[k]


def savings(x,y):
    # Each re-sampled unit is a different prompt with both matched orders intact.
    assert len(x)==len(y)==16 and min(y)>0
    rng=Random(151961)
    out=[]
    for _ in range(20000):
        sample=rng.choices(range(16),k=16)
        out.append(100*(1-sum(x[i] for i in sample)/sum(y[i] for i in sample)))
    out.sort()
    return 100*(1-sum(x)/sum(y)),out[499],out[19500]


def check_page(x,n):
    p=x['page']
    assert x['calls']>0 and x['calls']%48==0
    assert x['hits']=={'timed':36,'fresh':48}.get(x['arm'],0)*(x['calls']//48)
    assert p['outer']==x['calls']//4 and p['rows']==n*12
    assert 0<p['upload']<=p['coldBytes'] and p['miss']+p['hit']==4*p['experts']


def report(run):
    folder=RAW/run
    check=run.endswith('check')
    assert (folder/'status').read_text().strip()=='0'
    guard=(folder/'guard').read_text()
    assert 'child rc=0' in guard and 'release free' in guard and 'PREFLIGHT_OK' in guard
    assert guard.count('inkling=active')==guard.count('"offering":true')==2 and 'WATCHDOG KILL' not in guard
    old=load(RAW/'device01/events.jsonl')
    rows=load(folder/'events.jsonl')
    def get(event,a=None,source=rows):
        return [x for x in source if x['event']==event and (a is None or a==x['arm'])]
    def one(e,a=None):
        x,=get(e,a)
        return x
    assert rows[-1]['event']=='complete' and one('setup')['study']=='warm'
    assert all(x.get('peak',0)<=13*2**30 and x.get('rejected',0)==0 for x in rows)
    assert all(rows[0][k]==old[0][k] for k in ('hash','packet','mode','gpu','arch','vendor','node'))
    assert [x['arm'] for x in get('math')]==['active','zero'] and max(x['err'] for x in get('math'))<1e-4
    assert all(one('parts')[k]==old[3][k] for k in ('sha','host','inputs','arena','fresh'))
    assert one('parts')['sha']==one('immutable')['host']
    assert one('parts')['fresh']==one('immutable')['fresh']==digest(RAW/'breadth01_attention1.bin')
    assert one('immutable')['packet']==one('setup')['packet']==digest(ST14/'task_packets/rank1.bin')
    assert one('load')['end']==old[4]['end']
    assert len(get('query'))==64
    keep={}
    for a in ('base','fresh','timed','reset'):
        qs=get('query',a)
        prev=[r for r in get('query','base' if a=='reset' else a,old) if r['kind']=='fact']
        assert len(prev)==len(qs)==16
        for x,y in zip(qs,prev,strict=True):
            assert x['kind']=='fact' and all(x[k]==y[k] for k in ('case','prompt','greedy','choices','logits'))
            assert x['page']['orders']==y['page']['orders']
            check_page(x,x['length'])
        keep[a]=sum(i!=2 and x['greedy']==get('query','base')[i]['greedy'] for i,x in enumerate(qs))
        assert keep[a]==15
    prefix={a:one('prefix',a) for a in ARMS}
    assert prefix['timed']['source']==prefix['fresh']['source']
    assert len(set(x['digest'] for x in prefix.values()))==3
    for a,p in prefix.items():
        assert p['p']==(448 if a=='shots' else 18)
        assert p['meta']==4*p['p']+32 and p['size']>p['history']>0
        assert p['digest']==one('closed',a)['digest']
        check_page(p,p['p'])
        if a!='shots':
            on,off=get('bound',a),get('unbound',a)
            assert len(on)==len(off)==(5 if check else 36)
            assert all(x['buffers']==48512 and x['digest']==one('immutable')['packet' if a=='timed' else 'fresh'] for x in on)
    seq=list(sequence(check))
    assert [(x['round'],x['index'],x['order'],x['arm']) for x in get('serve')]==seq
    by={}
    for x in get('serve'):
        a,i=x['arm'],x['index']
        ref=[q for q in get('query',a,old) if q['kind']=='code'][i]
        assert x['case']==ref['case'] and x['prompt']==ref['prompt'] and x['length']==ref['length']
        assert x['length']==x['n']+prefix[a]['p']
        assert x['n']>0 and 1<=x['count']<=96
        assert x['wall']>x['first']>=x['restore']+x['bind']>0 and x['cleanup']>=0
        assert all(t>=0 for t in x['other']) and len(x['other'])==2
        for parts in [('bind','restore','generate','cleanup'),('first','tail','cleanup')]:
            assert abs(x['wall']-sum(x[k] for k in parts))<1.e-4
        if not i:
            assert x['entry']==prefix[a]['reference']
        check_page(x,x['n']+x['count']-1)
        if x['round']:
            assert all(x[k]==by[a,i,0][k] for k in ('count','ended','entry','logits','choices','prompt'))
            assert x['page']['orders']==by[a,i,0]['page']['orders']
        by[a,i,x['round']]=x
    print('# Restored example and specialist histories\n')
    print('| Method | Prefix tokens | KV B | KV plus loop B | Metadata B | Preparation ms | Save ms | Facts kept |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for a,p in prefix.items():
        print(f"| {a} | {p['p']} | {p['history']:,} | {p['size']:,} | {p['meta']} | {p['ms']:.2f} | {p['save']:.2f} | {keep.get(a,15)}/15 |")
    print(f"\nModel load {one('load')['ms']/1000:.3f} s. Peak tracked GPU buffers {one('complete')['peak']:,} B. "
          f"Maximum sampled RSS {max(x.get('rss',0) for x in rows):,} B. Base, active and restored fact logits match their respective full-input runs.")
    if check:
        print('\nOne restoration per program was exercised through generation. No timing inference.')
        return
    labels={a:h for n,a,h in map(str.split,(folder/'decoded').read_text().splitlines()) if n=='decoded'}
    assert set(labels)==set(ARMS)
    print('\n| Method | Native | Same texts as cold | Same complete logit traces as cold | Mean first ms | Attach ms | Restore ms | Tail ms | Cleanup ms | 16 requests s | Worst ms |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    times={}
    all_solved=True
    for a in ARMS:
        src=read(RAW/f'device01_{a}.score.json')
        dst=read(RAW/f'{run}_{a}.score.json')
        assert {**src['sha256'],'predictions':labels[a]}==dst['sha256']
        assert set(src['items'])==set(dst['items']) and len(dst['items'])==16
        identical=logits=0
        for i,q in enumerate(x for x in get('query',a,old) if x['kind']=='code'):
            x=by[a,i,0]
            name=x['case']
            v=dst['items'][name]
            assert v['tokens']==x['count'] and v['ended']==x['ended']
            assert v['sha_prompt']==src['items'][name]['sha_prompt']
            identical+=int(v['sha_text']==src['items'][name]['sha_text'])
            logits+=int(x['logits']==q['logits'])
        native=sum(q['pass_native'] for q in dst['items'].values())
        assert native==dst['totals']['pass_native']
        all_solved &= native==16
        qs=get('serve',a)
        times[a]=[(by[a,i,0]['wall']+by[a,i,1]['wall'])/2 for i in range(16)]
        avg=' | '.join(f"{sum(x[k] for x in qs)/32:.2f}" for k in ('first','bind','restore','tail','cleanup'))
        print(f"| {a} | {native}/16 | {identical}/16 | {logits}/16 | {avg} | {sum(times[a])/1000:.3f} | {max(x['wall'] for x in qs):.2f} |")
    print('\n| Method | Forward s | Reverse s | Median absolute repeat change % | Upload GB per 16 | Peer engine ms, both rounds |')
    print('|---|---:|---:|---:|---:|---:|')
    quiet=True
    for a in ARMS:
        qs=get('serve',a)
        totals=[sum(x['wall'] for x in qs if x['round']==r)/1000 for r in range(2)]
        jitter=median(100*abs(by[a,i,0]['wall']-by[a,i,1]['wall'])/times[a][i] for i in range(16))
        peer=sum(sum(q['other']) for q in qs)
        quiet &= peer==0
        print(f"| {a} | {totals[0]:.3f} | {totals[1]:.3f} | {jitter:.2f} | {sum(q['page']['upload'] for q in qs)/2e9:.3f} | {peer/1e6:.2f} |")
    print('\nPaired per-request savings, percentile intervals over these 16 cases. Positive favors the scheduled edit.\n')
    results={}
    for a in ('shots','fresh'):
        m,l,u=savings(times['timed'],times[a])
        results[a]=l
        print(f'- Against {a} {m:+.3f}% [{l:+.3f}, {u:+.3f}].')
    fit=sum(x['seconds'] for x in load(RAW/'breadth01.jsonl')
            if x.get('arm')=='attention1' and x['event'] in ('update','validation'))
    print(f'\nFresh update and validation time {fit:.3f} s. Earlier scheduled edit training excluded. '
          'Sums include reassignment and cleanup per request. No cold preparation in warm totals.')
    print('\n'+('Qualify for new independent lifecycle measurements.' if all_solved and quiet and min(results.values())>=5
                else 'No clean five percent lead over both controls on this screen.'))


if __name__=='__main__':
    report(sys.argv[1])
