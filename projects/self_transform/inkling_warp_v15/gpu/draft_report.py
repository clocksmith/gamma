"""Recount theoretical block prices only; no speed inference."""
import json
import sys
from pathlib import Path
from drafts import RULES,PRICES


def report(run):
    root=Path('receipts')
    data=list(map(json.loads,(root/f'{run}.drafts.jsonl').read_bytes().splitlines()))
    q=[x for x in map(json.loads,(root/run/'events.jsonl').read_bytes().splitlines()) if x.get('kind')=='code']
    assert len(data)==len(q)==48
    for i,(d,e) in enumerate(zip(data,q,strict=True)):
        assert (d['index'],d['arm'],d['answers'],d['order'],d['count'])==(
            i%16,e['arm'],e['choices'],e['page']['orders'],e['count'])
        for k in RULES:
            m=d['costs'][k]
            b,u=m['blocks'],m['again']
            assert len(b)==len(u)==3 and min(b+u)>=0 and u[2]==0 and u[0]+u[1]<=b[1]+b[2]
            assert m['attempts']==b[1]+2*b[2] and 0<=m['matched']<=m['attempts']
            assert sum(b)+m['matched']-(d['count']-1) in (0,1)
    print('# Proposals along previously generated answers\n')
    print('| Arm | Rule | One / two / three input calls | Replays of one / two | Matched drafts |')
    print('|---|---|---|---|---:|')
    totals=[]
    for arm in ('fresh','timed','shots'):
        a=[d for d in data if d['arm']==arm]
        assert len(a)==16
        n=sum(d['count']-1 for d in a)
        plans={'greedy':([n,0,0],[0,0,0])}
        for key in RULES:
            rows=[d['costs'][key] for d in a]
            agg=lambda k:sum(q[k] for q in rows)
            sums=lambda k:list(map(sum,zip(*(q[k] for q in rows),strict=True)))
            b,u=sums('blocks'),sums('again')
            plans[key]=(b,u)
            print(f"| {arm} | {key} | {b[0]} / {b[1]} / {b[2]} | {u[0]} / {u[1]} | {agg('matched')}/{agg('attempts')} |")
        for price in PRICES:
            def cost(k,cut):
                b,u=plans[k]
                return sum(x*(v+(0 if cut else z)) for x,v,z in zip(price,b,u,strict=True))/4
            conventional=min((cost(k,False),k) for k in plans if k!='route')
            strong=min((cost(k,True),k) for k in plans if k!='route')
            candidate=cost('route',True)
            totals.append(f"| {arm} | {n} | {price[1]/4:g} / {price[2]/4:g} | "
                          f"{conventional[1]} {conventional[0]:g} | {strong[1]} {strong[0]:g} | {candidate:g} | "
                          f"{1-candidate/strong[0]:.2%} |")
    print('\n| Arm | Greedy | Price of two / three | Best text + replay | Best text + cut | Route + cut | Gain vs same cut |')
    print('|---|---:|---|---|---|---:|---:|')
    print('\n'.join(totals))
    print('\nEach price is relative to one decode call. No prompt, switch, draft or commit costs. No wall clocks.')


if __name__=='__main__':
    report(sys.argv[1])
