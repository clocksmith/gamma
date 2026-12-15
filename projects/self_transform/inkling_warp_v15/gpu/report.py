"""Recompute a three-stage, counterbalanced screening result using raw clocks."""
import json
import random
import itertools
from pathlib import Path
from statistics import median
import sys


def check(v, why):
    if not v:
        raise ValueError(why)


def load(root, s):
    rows=[json.loads(line) for line in (root/('stage%d.jsonl'%s)).read_text().splitlines()]
    check(all(r['stage']==s for r in rows),'stage')
    p=rows[0]
    check(p['mode']=='measure' and p['vendor']=='amd' and 'radv' in p['gpu'].lower(),'hardware')
    check(rows[-1]['event']=='complete' and rows[-1]['peak']<=13*(1<<30),'completion')
    check(p['hash']=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17','model')
    check(p['packet']=='5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197','packet')
    check(p['trace']=='a64280df83281cff3593f95f24fa6850d2d7f4b2430e999c5a1c78cda151cbfd','tokens')
    check([r['arm'] for r in rows if r['event']=='math' and r['err']<1.e-4]==['active','zero'],'math')
    if s!=2:
        cuts={r['arm']:r['sha'] for r in rows if r['event']=='boundary'}
        check(cuts['base']==cuts['zero']!=cuts['active'],'handoff')
    rng=random.Random(159356773708930)
    orders=[]
    for _ in range(2):
        block=list(itertools.permutations('bza'))
        rng.shuffle(block)
        orders.extend(block)
    names=dict(b='base',z='zero',a='active')
    expected=[('verify',0,x) for x in names.values()]
    expected.extend((k,i,'base') for i in range(6) for k in ('noise1','noise2'))
    expected.extend(('matched',i,names[a]) for i,t in enumerate(orders) for a in t)
    runs={}
    for r in rows:
        if r['event']!='row':
            continue
        key=r['kind'],r['pair'],r['arm']
        check(key not in runs,'repetition')
        check(r['calls']==[6,36,6][s]*32 and r['hits']==(0 if r['arm']=='base' else r['calls']),'dispatches')
        check(len(r['spans'])==32 and all(0<x<r['wall'] for x in r['spans']),'clock')
        check(len(r['other'])==2 and min(r['other'])>=0,'other processes')
        check(r['rejected']==0 and r['ramAvailable']>=32*(1<<30) and r['gttFree']>=12*(1<<30),'resource guard')
        check(abs(sum(r['spans'])-r['gpu'])<1.e-6,'sum')
        r['prefill']=r['spans'][0]
        r['decode']=sum(r['spans'][1:])
        if s==2 and r['arm']!='active':
            check(r['matched']==32 and r['top']==p['trace'],'greedy replay')
        runs[key]=r
    check(list(runs)==expected,'run order')
    a,b,c=[runs['verify',0,x]['logitDigest'] for x in names.values()]
    check(a==b and a!=c,'logits')
    return runs


def main(root):
    stages=[load(root,i) for i in range(3)]
    print("""# AMD WebGPU | fixed continuation, three stages

One prefill of 13 tokens and 31 single steps. Each sample is the sum across three distinct runs covering 6, 36 and 6 block visits. The primary comparison is the GPU time for all blocks. The staged walls repeat surrounding work. Neither is resident end-to-end latency.
""")
    def quiet(ks):
        return all(sum(s[k]['other'])==0 for k in ks for s in stages)
    noise=[i for i in range(6) if quiet([(k,i,'base') for k in ('noise1','noise2')])]
    triples=[i for i in range(12) if quiet([('matched',i,k) for k in ('base','zero','active')])]
    print('Quiet controls',len(noise),'/ 6. Quiet matched blocks',len(triples),'/ 12.')
    print('\n| Clock | Base ms | Zero ms | Active ms | Floor % | Zero/base Δ % | Median interval % | Active/zero Δ % |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    enough=len(noise)==6 and len(triples)==12
    decision='insufficient quiet repetitions'
    if noise and triples:
        for metric in ('gpu','prefill','decode','wall'):
            def total(k,i,a):
                return sum(s[k,i,a][metric] for s in stages)
            floor=max(abs(100*(total('noise2',i,'base')/total('noise1',i,'base')-1)) for i in noise)
            A,B,C=([total('matched',i,q) for i in triples] for q in ('base','zero','active'))
            cost=sorted(100*(b/a-1) for a,b in zip(A,B))
            diff=median(100*(c/b-1) for b,c in zip(B,C))
            interval=f'{cost[2]:.3f} to {cost[9]:.3f}' if enough else 'unavailable'
            print(f'| {metric} | {median(A):.3f} | {median(B):.3f} | {median(C):.3f} | {floor:.3f} | {median(cost):.3f} | {interval} | {diff:.3f} |')
            if metric=='gpu' and enough:
                decision=('retire the 5% block-time opportunity' if cost[9]+floor<5 else
                          'investigate an installed comparison' if cost[2]-floor>5 else 'unresolved at this noise floor')
    print('\nFrozen decision — '+decision+'.')
    active=[stages[-1]['matched',i,'active']['matched'] for i in triples]
    if active:
        print(f'\nThe active arm agreed with {min(active)} to {max(active)} of 32 original next-token choices along the forced prefix. This is a behavior check, not task accuracy.')


if __name__=='__main__':
    main(Path(sys.argv[1]))
