"""Verify a continuous 48-step GPU computation against three independent stages."""
import json
from pathlib import Path
import re
import sys


def load(path):
    return [json.loads(row) for row in Path(path).read_text().splitlines()]


def check(folder, mode):
    assert mode in ('probe','trace')
    n=2 if mode=='probe' else 32
    folder=Path(folder)
    rows=load(folder/'events.jsonl')
    assert [x['event'] for x in rows]==['setup','math','math','parts','load']+4*['row']+['immutable','complete']
    assert (folder/'status').read_text().strip()=='0'
    guard=(folder/'guard').read_text()
    assert 'child rc=0' in guard and 'PREFLIGHT_OK' in guard
    assert guard.count('inkling=active')==2 and guard.count('"offering":true')==2
    assert 'release free' in guard and 'WATCHDOG KILL' not in guard
    reference=load('receipts/'+('gpucheck1' if n==2 else 'gpum01')+'/stage2.jsonl')
    assert reference[-1]['event']=='complete'
    a=rows[0]
    assert a['mode']==mode
    for k in ('hash','packet','trace','vendor','arch','gpu','node'):
        assert a[k]==reference[0][k],k
    assert max(r['err'] for r in rows[1:3])<1e-4
    assert rows[3]['host']==8790736896 and rows[3]['arena']==1082916864
    assert re.fullmatch('[0-9a-f]{64}',rows[3]['sha'])
    assert rows[-2]['host']==rows[3]['sha'] and rows[-2]['packet']==a['packet']
    for x in rows:
        if 'peak' in x:
            assert x['ramAvailable']>=32*2**30 and x['gttFree']>=12*2**30
            assert x['rejected']==0 and 0<=x['live']<=x['peak']<=13*2**30
    ref={x['arm']:x for x in reference if x.get('kind')=='verify'}
    print('###',mode,'·',n,'positions')
    print()
    print('| Arm | Logits equal to staged | Top choices agreeing with base | Calls | Outer bytes uploaded | Bytes avoided | Wall ms | Concurrent engine ms |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    for x,arm in zip(rows[5:9],('base','zero','active','reset')):
        assert arm==x['arm']
        z=ref['base' if arm=='reset' else arm]
        for k in ('top','logitDigest','matched'):
            assert x[k]==z[k],(arm,k)
        assert (x['calls'],x['marks'])==(n*48,n*2)
        assert x['hits']==(0 if arm in ('base','reset') else 48*n)
        p=x['paged']
        assert (p['outer'],p['rows'],p['readback'])==(12*n,12*(n+12),32*12*(n+12))
        assert p['miss']+p['hit']==4*p['experts']
        assert 8*p['outer']<=p['experts']<=8*p['rows']
        assert 0<p['upload']<=p['coldBytes'] and 0<p['pagingMs']<=x['wall']
        assert (p['upload']==p['coldBytes'])==(p['hit']==0)
        assert arm!='base' or p['hit']==0
        if arm in ('zero','reset'):
            b=rows[5]['paged']
            for k in ('orders','experts','coldBytes'):
                assert p[k]==b[k]
        assert len(x['other'])==2 and min(x['other'])>=0
        print(f"| {arm} | yes | {x['matched']}/{n} | {x['calls']} | {p['upload']:,} | "
              f"{p['coldBytes']-p['upload']:,} | {x['wall']:.1f} | {sum(x['other'])/1e6:.2f} |")
    print()
    print(f"Host bank {rows[3]['host']:,} B. Upload arena {rows[3]['arena']:,} B. "
          f"Peak tracked GPU buffers {rows[-1]['peak']:,} B. "
          f"Highest sampled process RSS {max(x.get('rss',0) for x in rows):,} B. "
          f"Load including bank check {rows[4]['ms']/1000:.2f} s.")
    print()
    return rows[3]['sha']


if __name__=='__main__':
    assert 2<=len(sys.argv)<=3
    a=check(sys.argv[1],'probe')
    if len(sys.argv)==3:
        assert check(sys.argv[2],'trace')==a
