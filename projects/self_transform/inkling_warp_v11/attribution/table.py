"""Report every fitted condition, each starting point and adjusted validation stream."""
import json
from pathlib import Path
from split import TASKS,ARMS,average

r=json.loads(Path('values.json').read_text())
assert r['independent']
print('# Which loss fell?\n')
print('Means across the three priority tables, weighted equally. All values use the four opposite pairs in each fitting set. The common cost is removable by one intercept per table. Pair centers cost the additional loss from using a shared intercept instead of one offset per pair. The gap term uses only within-pair differences.\n')
print('| Condition | After updates | Mean loss | Gap | Pair centers | Common |')
print('|---|---:|---:|---:|---:|---:|')
for a in ARMS:
    for n in ('0','3','25'):
        c=r['states'][a][n]
        vals=[average(c[t][k] for t in TASKS) for k in ('loss','gap','centers','shared')]
        print('|',a,'|',n,'|',' | '.join(f'{v:.6f}' for v in vals),'|')
print('\n## Contributions to each change\n')
print('Positive differences indicate reduced cost. The last two loss columns compare the initial scores with a fitted intercept against the final raw scores. A share above 100% means a loss component increased elsewhere. No share is defined for increases or ties.\n')
print('| End | Start | Loss decrease | Gap | Centers | Common | Share | Initial adjusted | Final raw | Majority |')
print('|---|---|---:|---:|---:|---:|---:|---:|---:|---|')
def row(name,ref,s):
    x=s['change']
    share='—' if s['share'] is None else f"{100*s['share']:.2f}%"
    print('|',name,'|',ref,'|',' | '.join(f'{x[k]:+.5f}' for k in ('loss','gap','centers','shared')),
          '|',share,'|',f"{s['initial_offset_only']:.5f}",'|',f"{s['observed_end']:.5f}",'|',
          'yes' if s['majority'] else 'no','|')
row('original 3','base',r['changes']['three'])
for a in ARMS:
    for key in ('own','original'):
        row(a+' 25',key,r['changes'][a][key])
print('\n## Moving a single cutoff after 25 steps\n')
print('The offset comes from the eight fitting scores and the known equal label counts. Here it is applied once to the fixed validation logits, with zero for the joint task. Correct decisions are out of 16 and pairs out of eight. No leg uses the hindsight oracle for prediction.\n')
print('| Setting | Stream | Offset | Ordered | Complete | Adjusted complete | Raw correct | Adjusted correct |')
print('|---|---|---:|---:|---:|---:|---:|---:|')
for a in ARMS:
    for t in [*TASKS,'intake+appeal']:
        x=r['validation'][a][t]
        raw=x['raw']
        after=x.get('fit_adjusted',raw)
        b='—' if 'offset' not in x else f"{x['offset']:+.5f}"
        print('|',a,'|',t,'|',b,'|',raw['ordered'],'|',raw['complete_pairs'],'|',
              after['complete_pairs'],'|',raw['correct'],'|',after['correct'],'|')
