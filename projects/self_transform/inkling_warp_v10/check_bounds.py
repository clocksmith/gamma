"""Check the interval overlap calculation against direct enumeration of all sign partitions."""
from ordering import bounds
from itertools import product
import json
from pathlib import Path

for trial in product(range(-1,2),repeat=6):
    ps=list(zip(trial[::2],trial[1::2]))
    b=bounds(ps)
    predictions=[[(n>t,y>t) for n,y in ps] for t in [-1.5,-.5,.5,1.5]]
    assert b['max_complete']==max(sum(int(not n and y) for n,y in pred) for pred in predictions)
    assert b['max_correct']==max(sum(int(not n)+int(y) for n,y in pred) for pred in predictions)
    assert b['max_complete']<=b['ordered']
v=json.loads(Path('verdict.json').read_text())
o=json.loads(Path('ordering.json').read_text())
for k,r in o.items():
    for arm in ('base','rank4','icl4','icl8'):
        a=r[arm]
        assert a['complete']==v['tasks'][k]['arms'][arm]['complete_pairs']
        assert a['complete']<=a['max_complete']<=a['ordered']
        assert a['max_correct']>=v['tasks'][k]['arms'][arm]['correct']
    assert r['base']['ordered']+r['order_fixed']-r['order_lost']==r['rank4']['ordered']
print('729 tied and untied threshold fixtures and 16 observed comparisons passed.')
