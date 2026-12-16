"""Check the conventional slot-filling comparison before any selector study."""
import json
from pathlib import Path
from desks import DESKS

NAMES=('free','path','typed')


def report():
    obj=json.loads(Path('receipts/desk-text.json').read_bytes())
    counts=[]
    ids=[]
    print('# Text-only classification and field extraction on known development requests')
    for row,n in zip(obj['rows'],(192,256),strict=True):
        assert row['fit']==n and row['matrix_bytes']>0
        rec=row['outputs']
        ids.append([(r['desk'],r['id']) for r in rec])
        assert len(rec)==len(set(r['id'] for r in rec))==128
        for r in rec:
            assert r['action'] in (0,1)
            for k in NAMES:
                assert r[k+'_fields'] in (0,1) and r[k]==r[k+'_fields']*r['action']
        print(f"\n## {n} fitting requests, {row['matrix_bytes']:,} coefficient and intercept bytes\n")
        print('| Desk | Cases | Action | Free | Transition | Typed |')
        print('|---|---:|---:|---:|---:|---:|')
        for d in [*DESKS,'all']:
            q=[r for r in rec if d=='all' or r['desk']==d]
            assert len(q)==(128 if d=='all' else 4*len(DESKS[d].split()))
            total=[sum(x[k] for x in q) for k in ('action',*NAMES)]
            print('|',d,'|',len(q),'|',' | '.join(map(str,total)),'|')
            if d=='all':counts.extend(total[1:])
    assert ids[0]==ids[1]
    top=max(counts)
    print(f"\nBest complete result {top}/128 ({top/128:.2%}). "
          f"Headroom to perfect {(128-top)/128:.2%}. Libraries {', '.join(obj['version'])}.")
    print('\nMatrix sizes exclude vocabulary, solver state and tag tables. A correct action alone earns no credit.')


if __name__=='__main__':
    report()
