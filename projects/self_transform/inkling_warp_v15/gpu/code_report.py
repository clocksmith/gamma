"""Independent comparison of raw GPU code completions to three CPU references."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from recount import read, digest, logits, RAW, ST14
from page_report import load


def report(run,parity):
    folder=RAW/run
    assert (folder/'status').read_text().strip()=='0'
    guard=(folder/'guard').read_text()
    assert 'child rc=0' in guard and 'release free' in guard and 'PREFLIGHT_OK' in guard
    assert guard.count('inkling=active')==guard.count('"offering":true')==2 and 'WATCHDOG KILL' not in guard
    reference=load(RAW/parity/'events.jsonl')
    rows=load(folder/'events.jsonl')
    assert rows[-1]['event']==reference[-1]['event']=='complete'
    def records(e,a=None):
        return [r for r in rows if r['event']==e and (a is None or r['arm']==a)]
    def one(e,a=None):
        x,=records(e,a)
        return x
    assert one('setup')['mode']=='code'
    for k in ('hash','packet','vendor','arch','gpu','node'):
        assert rows[0][k]==reference[0][k],k
    assert one('parts')['sha']==reference[3]['sha']==one('immutable')['host']
    assert one('parts')['inputs']=='f673522ca938ce1e6283c6f20d96d7f56fe0009f25e97adf10e8104178ba5666'
    assert one('parts')['fresh']==one('immutable')['fresh']==digest(RAW/'breadth01_attention1.bin')
    assert one('immutable')['packet']==one('setup')['packet']==digest(ST14/'task_packets/rank1.bin')
    assert [x['arm'] for x in records('math')]==['active','zero']
    assert max(x['err'] for x in records('math'))<1e-4
    assert len(records('query'))==16*(1+2+3+3)
    for x in rows:
        if 'peak' in x:
            assert x['ramAvailable']>=32*2**30 and x['gttFree']>=12*2**30
            assert x['rejected']==0 and 0<=x['live']<=x['peak']<=13*2**30
    for x in records('query'):
        n=x['count']
        assert (x['choicesFile'] is None if x['kind']=='fact' else len(x['choicesFile'])==64)
        assert 1<=n<=96 and x['wall']>=x['first']>0 and min(x['other'])>=0
        p=x['page']
        assert p['rows']==12*(x['length']+n-1)
        assert p['outer']*4==x['calls'] and x['calls']%48==0
        assert x['hits']=={'fresh':48,'timed':36}.get(x['arm'],0)*(x['calls']//48)
        assert 0<p['upload']<=p['coldBytes'] and p['miss']+p['hit']==4*p['experts']
    def facts(arm):
        xs=[x for x in records('query',arm) if x['kind']=='fact']
        assert len(xs)==16 and all(x['count']==1 for x in xs)
        return xs
    cpu,=[r for r in load(RAW/'cpu01.jsonl') if r.get('arm')=='neutral' and 'top' in r]
    base=facts('base')
    assert cpu['sha']==logits
    same_ref=[x['greedy'] for x in base]==cpu['top']
    keep=[i for i in range(16) if i!=2]  # From the pinned retention tokenizer and original CPU check.
    gold=cpu['top'][:]
    assert gold[2]==146946
    gold[2]=145914
    native=[i for i in range(16) if base[i]['greedy']==gold[i]]
    labels={a:h for name,a,h in map(str.split,(folder/'decoded').read_text().splitlines()) if name=='decoded'}
    print('# Continuous GPU generation on development requests\n')
    print(('All base fact decisions match the CPU.' if same_ref else
           'Different base decisions. Strict cross-backend transfer fails. Scores are diagnostic only.')+'\n')
    print(f'| Program | Native /16 | Translated or native /16 | CPU facts /15 | GPU facts /{len(native)} | Texts same as CPU | Passed on CPU only | Passed on GPU only |')
    print('|---|---:|---:|---:|---:|---:|---|---|')
    costs=[]
    paired=[]
    arms=('fresh','timed','shots')
    assert [e['arm'] for e in records('closed')]==list(arms)
    for a,ref in zip(arms,(RAW/'breadth01_attention1.score.json',RAW/'visits01_e101.score.json',
                          ST14/'receipts/shots.score.json'),strict=True):
        after=facts('after'+a)
        current=facts(a) if a!='shots' else base
        for j,(x,y,z) in enumerate(zip(base,after,current,strict=True)):
            assert x['case']==y['case']==z['case'] and x['prompt']==y['prompt']==z['prompt']
            for k in ('choices','logits','greedy'):
                assert x[k]==y[k]
            assert x['page']['orders']==y['page']['orders']
        kept=sum(current[i]['greedy']==gold[i] for i in keep)
        local=sum(current[i]['greedy']==gold[i] for i in native)
        src=read(ref)
        dst=read(RAW/f'{run}_{a}.score.json')
        h=dict(dst['sha256'])
        assert h.pop('predictions')==labels[a]
        assert h=={k:v for k,v in src['sha256'].items() if k!='predictions'}
        qs=[q for q in records('query',a) if q['kind']=='code']
        items=dst['items']
        assert len(qs)==len(items)==16 and set(items)==set(src['items'])=={q['case'] for q in qs}
        for q in qs:
            v=items[q['case']]
            assert (q['count'],q['ended'])==(v['tokens'],v['ended'])
            assert v['sha_prompt']==src['items'][q['case']]['sha_prompt']
        for k in ('pass_native','pass_alternate'):
            assert dst['totals'][k]==sum(v[k] for v in items.values())
        same=sum(v['sha_text']==src['items'][k]['sha_text'] for k,v in items.items())
        good=lambda d:{k for k,v in d['items'].items() if v['pass_native']}
        names=lambda s:', '.join(sorted(s)) or '—'
        print(f"| {a} | {len(good(dst))} | {dst['totals']['pass_alternate']} | {kept} | {local} | "
              f"{same} | {names(good(src)-good(dst))} | {names(good(dst)-good(src))} |")
        add=lambda k:sum(x[k] for x in qs)
        on=off=0
        if a!='shots':
            bind=one('bound',a)
            assert bind['digest']==one('immutable')['packet' if a=='timed' else 'fresh']
            assert bind['buffers']==12032*4+24*16
            on,off=bind['ms'],one('unbound',a)['ms']
        costs.append(f"| {a} | {add('length')} | {add('count')} | {on:.2f} | {off:.2f} | "
                     f"{add('wall')/1000:.3f} | {add('first')/16000:.3f} | "
                     f"{sum(r['page']['upload'] for r in qs)/1.e9:.3f} | {sum(sum(r['other']) for r in qs)/1.e6:.1f} |")
        paired.append([(x['case'],x['length'],x['prompt']) for x in qs])
    assert paired[0]==paired[1]
    assert [(k,n+430) for k,n,p in paired[0]]==[(k,n) for k,n,p in paired[2]]
    print('\n| Program | Input tokens | Output tokens | Bind ms | Detach ms | 16 requests s | Mean time to first logits s | Uploaded GB | Peer engine ms |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    print('\n'.join(costs))
    print(f"\nLoad {one('load')['ms']/1.e3:.2f} s. Peak tracked GPU buffers {rows[-1]['peak']:,} B. "
          f"Highest sampled process RSS {max(x.get('rss',0) for x in rows):,} B. "
          f"Time for 96 single-position factual checks {sum(r['wall'] for r in records('query') if r['kind']=='fact')/1000:.2f} s.")
    print('\nFixed order on a shared device. No cache carried across requests. These times include instrumented expert transfers and logit checks. '
          'No speed ranking. Facts use the bare factual prompts, including in the demonstration arm.')


if __name__=='__main__':
    report(*sys.argv[1:])
