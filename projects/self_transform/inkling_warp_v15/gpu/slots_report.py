"""Compare exact candidate remaps with controls under the same capacity."""
import json
from pathlib import Path
import sys

modes=['lru','freq','density','decay','soon','clock']
strategies=[p+'-'+s for p in ('even','wide') for s in modes]


def compare(run):
    loc=Path('receipts')
    records=json.loads((loc/(run+'.residency.json')).read_bytes())
    layout=json.loads((loc/(run+'.slots.json')).read_bytes())
    assert len(records)==len(layout)==48
    out={}
    for arm in ['fresh','timed','shots']:
        q=[x for x in records if x['arm']==arm]
        data=[x for x in layout if x['arm']==arm]
        assert len(q)==len(data)==16
        for i,(c,m) in enumerate(zip(q,data,strict=True)):
            assert c['index']==i and c['order']==m['order']
            assert m['meta']==28160 and m['extra']%384==0 and m['extra']>0
            assert all(c['future']<=m[k]<=c['cold'] and m[k]%248832==0 for k in strategies)
        out[arm]={k:sum(t[k]+t['extra'] for t in data) for k in strategies}
        out[arm].update({k:sum(x[k] for x in q) for k in ('actual','lru','freq','prior','future')})
    print('# Remapping outer expert addresses\n')
    print('| Rule | Fresh GB | Timed GB | Four examples GB |')
    print('|---|---:|---:|---:|')
    for k in ('actual','lru','freq','prior',*strategies,'future'):
        print('|',k,'|',' | '.join(f'{m[k]/1e9:.3f}' for m in out.values()),'|')
    print('\nDecimal GB. A layout name includes uploading the new indices. '
          'The four flexible rules without a layout get free addressing. Future sees the whole request.\n')
    print('| Arm | Best control | Upload saving, wide-clock | Best implemented-layout control | Gap to that control |')
    print('|---|---|---:|---|---:|')
    for arm,m in out.items():
        ref=[k for k in strategies if not k.endswith('-clock')]
        conventional=min(ref,key=m.get)
        best=min(ref+['actual','lru','freq','prior'],key=m.get)
        gain=lambda k:1-m['wide-clock']/m[k]
        print(f'| {arm} | {best} | {gain(best):.2%} | {conventional} | {gain(conventional):.2%} |')
    print('\nEach request starts empty. All traffic except actual is reconstructed offline. '
          'The check simulates row identities in all four device buffers, without measuring elapsed GPU time.')


if __name__=='__main__':
    compare(sys.argv[1])
