"""Recount host-to-queue bytes. No inference or access to prompts."""
import json
from pathlib import Path
import sys


def report(run):
    root=Path('receipts')
    logs=list(map(json.loads,(root/run/'events.jsonl').read_text().splitlines()))
    rows=json.loads((root/(run+'.residency.json')).read_bytes())
    assert len(rows)==48
    print('## Traffic under different expert placements\n')
    columns=('cold','actual','lru','freq','prior','future')
    print('| Program | Cold GB | Current GB | LRU GB | Local counts GB | Prior counts GB | Oracle GB | Prior over best local | Oracle over best local |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for arm in ('fresh','timed','shots'):
        qs=[e for e in logs if e.get('kind')=='code' and e['arm']==arm]
        group=[x for x in rows if x['arm']==arm]
        assert len(qs)==len(group)==16
        for i,(x,q) in enumerate(zip(group,qs,strict=True)):
            v=q['page']
            assert (i,v['orders'],v['upload'],v['coldBytes'])==(x['index'],x['order'],x['actual'],x['cold'])
            assert all(isinstance(x[k],int) and x['cold']>=x[k]>=x['future']>0
                       and x[k]%248832==0 for k in columns)
        t={k:sum(x[k] for x in group) for k in columns}
        best=min(t[k] for k in ('actual','lru','freq'))
        lift=lambda k:1-t[k]/best
        print(f'| {arm} | '+' | '.join(f'{t[k]/1e9:.3f}' for k in columns)
              +f" | {lift('prior'):.2%} | {lift('future'):.2%} |")
    print('\nDecimal GB over 16 code requests. Cold and current follow the device event counters. '
          'The other columns simulate flexible placement at the same data capacity. Positive means fewer uploaded bytes. '
          'The oracle has access to the complete future trace. No timing claim.')


if __name__=='__main__':
    report(*sys.argv[1:])
