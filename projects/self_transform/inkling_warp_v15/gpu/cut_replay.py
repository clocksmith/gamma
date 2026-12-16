"""Distinguish changing the proposed suffix from changing verifier batch width."""
from pathlib import Path
import sys
from page_report import load


def run(root):
    rows=load(root/'events.jsonl')
    guard=(root/'guard').read_text()
    assert 'child rc=0' in guard and 'release free' in guard and 'PREFLIGHT_OK' in guard
    assert guard.count('inkling=active')==guard.count('"offering":true')==2 and 'WATCHDOG KILL' not in guard
    assert (root/'status').read_text().strip()=='0'
    assert rows[0]['study']=='cut' and rows[-1]['event']=='complete'
    for row in rows:
        if 'peak' in row:
            assert row['peak']<=13*2**30 and row['rejected']==0
            assert row['gttFree']>=12*2**30 and row['ramAvailable']>=32*2**30
    def one(kind):
        r,=[r for r in rows if r['event']==kind]
        return r
    assert one('parts')['sha']==one('immutable')['host']
    assert one('parts')['fresh']==one('bound')['digest']==one('immutable')['fresh']
    assert one('parts')['inputs']=='f673522ca938ce1e6283c6f20d96d7f56fe0009f25e97adf10e8104178ba5666'
    # Both unbound phases record "base". Group by the actual bind/unbind events.
    i,j=rows.index(one('bound')),rows.index(one('unbound'))
    assert i<rows.index(one('cancel'))<j
    phases={}
    for name,part in [('base',rows[:i]),('fresh',rows[i+1:j]),('reset',rows[j+1:])]:
        phases[name]=[q for q in part if q['event']=='cut']
        assert all(r['arm']==('fresh' if name=='fresh' else 'base') for r in phases[name])
    assert [len(x) for x in phases.values()]==[9,9,3]
    records=[r for part in phases.values() for r in part]
    changed=0
    fields=('start','before','read','committed','logits','extended')
    print('| Arm | Retain / verify | Suffix invariant | Same committed KV | Same history | Same retained scores | Same next logits | Same next state |')
    print('|---|---:|---|---|---|---|---|---|')
    groups={}
    for a in ('base','fresh','reset'):
        for k,n in ([(1,2)] if a=='reset' else [(1,2),(1,3),(2,3)]):
            ref,x,y=[r for r in phases[a] if (r['k'],r['n'])==(k,n)]
            for r in (x,y):
                changed+=int([q['top'] for q in r['read']+[r['logits']]]!=
                             [q['top'] for q in ref['read']+[ref['logits']]])
            groups[a,k,n]=[ref,x,y]
            assert [r['variant'] for r in (ref,x,y)]==['replay','cut','other']
            for r in (ref,x,y):
                assert r['start']==ref['start'] and r['before']==ref['before']
                assert len(r['read'])==k and r['committed']['len']==12+k and r['extended']['len']==13+k
                assert r['committed']['convBytes']==48*3*(2*1024+2*2304)*4
                if r is ref:
                    assert r['moves'] is None
                else:
                    assert r['moves']['scratch']==k*2304*4 and r['moves']['copies']>=576
            same=[all(x[f]==y[f] for f in fields),x['committed']['kv']==ref['committed']['kv'],
                  x['committed']['conv']==ref['committed']['conv'],x['read']==ref['read'],
                  x['logits']==ref['logits'],x['extended']==ref['extended']]
            print(f'| {a} | {k}/{n} | '+' | '.join('yes' if q else 'no' for q in same)+' |')
    for a in ('base','fresh'):
        for r,s in zip(groups[a,1,2],groups[a,1,3],strict=True):
            assert all(r[f]==s[f] for f in fields)
    assert one('cancel')['reset']==groups['fresh',1,3][0]['before']
    for u,v in zip(groups['base',1,2],groups['reset',1,2],strict=True):
        assert all(u[f]==v[f] for f in fields)
    costs=sorted(q['moves']['ms'] for q in records if q['moves'])
    print(f"\n{len(costs)} cuts. Middle two times {costs[6]:.3f} and {costs[7]:.3f} ms. "
          f"Maximum {max(costs):.3f} ms. Recorded buffer peak {rows[-1]['peak']:,} B.")
    print(f"\nChanged a retained or following greedy choice in {changed} of {len(costs)} cuts.")
    print("\nOne cancellation restored the prefix. The three reset checks reproduced the original cases.")


if __name__=='__main__':
    run(Path('receipts')/sys.argv[1])
