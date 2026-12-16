"""Compare two static scalar rivals with the selected timing rule."""
import json
from math import isclose, sqrt
from paths_report import parse,heading
from recount import RAW,require,ST14,digest

heading('Can a fixed scalar reproduce the selected visit pattern?')
e,g,h=parse('amplitude01',['e101','peak','mean'])
q=g('plan')
require(q['source']==digest(ST14/'task_packets/rank1.bin') and
        isclose(q['gains']['peak'],sqrt(1.5)) and isclose(q['gains']['mean'],sqrt(2/3)),'arms')
prior=list(map(json.loads,(RAW/'visits01.jsonl').read_text().splitlines()))
for k in ('active','decode'):
    expected,=[x['sha'] for x in prior if x['event']==k and x['arm']=='e101']
    require(expected==g(k,'e101')['sha']==q['ref'][k],'repeat')
for arm in h:
    s=g('count',arm)
    require(s['calls']*(108 if arm=='e101' else 144)==s['corrected'],'dispatches')
require(h['e101']==(16,True),'baseline')
matched=[a for a in ['peak','mean'] if h[a]==h['e101']]
print('\nFixed controls matching both counts — '+(', '.join(matched) or 'none')+'.')
print(f"\nWall {e[-1]['seconds']:.2f} s. Peak RSS {e[-1]['peak_kib']:,} KiB.")
