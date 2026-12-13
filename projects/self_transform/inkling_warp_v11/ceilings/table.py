"""Compare the complete bit-vector ceilings to the already archived continuous contrasts."""
import json
from pathlib import Path
a=json.loads(Path('bounds.json').read_text())
f=json.loads(Path('../facts/verdict.json').read_text())['tasks']
print('# Where did the missing pairs go?\n')
print('Each task has 16 opposite-label development pairs. All columns count pairs. The four middle loss columns between Written and Ordered sum to 16 minus Written.\n')
print('| Policy | Written | Same answers | Cycle loss | Cutoff loss | Rule gap | Ordered | Complete | Confidence order | Confidence ceiling |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
sums=[]
for k,name in zip(a,['Disagreement','Exactly two','Permission','Amendments']):
    d=a[k]['facts']
    m=f[k]['signed_margin']
    assert m['zero_margins']==0 and d['written']==m['complete_pairs']
    r=[d['written'],*d['gap'],d['ordered'],d['complete'],m['ordered'],m['increasing_ceiling']]
    print('|',name,'|',' | '.join(map(str,r)),'|')
    sums.append(r)
    for rep in ['name','position','name_position']:
        x=a[k][rep]
        assert (x['ordered'],x['complete'],x['correct'])==(8,8,16)
    assert a[k]['report']['identical']==16
print('| Total |',' | '.join(str(sum(c)) for c in zip(*sums)),'|\n')
print('Written uses the prescribed rule on yes/no answers. Ordered and Complete maximize the two objectives independently over arbitrary functions of those same answers. The last columns keep the original factual margins and compare the best YES and NO assignments. Only the order uses no validation labels for selection. The confidence ceiling gives each policy its own hindsight threshold.')
