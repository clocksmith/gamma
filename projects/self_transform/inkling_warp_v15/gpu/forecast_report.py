"""Count possible correct hidden transfers and excess bytes, including failures."""
from pathlib import Path
import json
import sys
from forecast import MODE,SIZE


def report(run):
    root=Path('receipts')
    data=json.loads((root/(run+'.forecast.json')).read_text())
    events=list(map(json.loads,(root/run/'events.jsonl').read_bytes().splitlines()))
    q=[r for r in events if r.get('kind')=='code']
    assert len(q)==len(data)==48
    for r,x in zip(q,data,strict=True):
        assert (r['arm'],r['page']['orders'],r['count']-1)==(x['arm'],x['order'],x['calls'])
        assert x['total']==sum(SIZE)*8*x['calls']
        assert x['total']>=x['cold']>=x['tail']>=x['oracle']>=0
        assert 0<=x['sent']<=sum(SIZE[6:])*4*x['calls']
        assert all(0<=x[k]<=min(x['oracle'],x['sent']) for k in MODE[:-1])
    print('## Can the first six layers anticipate the final six?\n')
    print('| Program | Decode steps | Cold GB | Speculated GB | Useful GB | Best control | Excess GB | Advantage / cold |')
    print('|---|---:|---:|---:|---:|---|---:|---:|')
    details=[]
    for arm in ['fresh','timed','shots']:
        rows=[r for r in data if r['arm']==arm]
        assert len(rows)==16
        agg=lambda k:sum(x[k] for x in rows)
        best=max(MODE[:-2],key=agg)
        useful=agg('prelude')
        cold=agg('cold')
        wasted=agg('sent')-useful
        print(f"| {arm} | {agg('calls')} | {cold/1e9:.2f} | {agg('sent')/1e9:.2f} | {useful/1e9:.2f} | "
              f"{best} | {wasted/1e9:.2f} | {(useful-agg(best))/cold:.2%} |")
        details.append('| '+arm+' | '+' | '.join(f'{agg(k)/cold:.2%}' for k in MODE)+' |')
    print('\nShare of all twelve outer layers’ cold bytes predicted before the core, by rule.\n')
    print('| Program | '+' | '.join(MODE)+' |')
    print('|---|'+'---:|'*len(MODE))
    print('\n'.join(details))
    print('\nOne speculative transfer can be useful only if the correct row is eventually demanded. '
          'This estimates opportunities. It does not assume that any of the transfer can actually be hidden.')


if __name__=='__main__':
    report(sys.argv[1])
