"""Recount the frozen choice without importing the selector or path enumerator."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys

where=Path(__file__).resolve().parent
data=where.parent/'receipts/queues'
plan=json.loads((where/'assigned.json').read_bytes())
table=json.loads((where/'totals.json').read_bytes())
target=json.loads(Path(sys.argv[1]).read_bytes())
assert len(target)==160
lookup={}
for name in ['plain','retrieve','cache']:
    with ZipFile(data/(name+'.zip')) as z:
        vote=json.loads(z.read('stream/predictions.json'))['base']
    lookup[name]={k:vote[k] for k in target}
for name,rec in table['proposals'].items():
    for item,y in target.items():
        j=item[:3]
        if name=='fixed':
            p=[plan['global_choice']]*2
        elif name=='split':
            p=[plan['choices'][k+'20'][j] for k in ('first','second')]
        else:
            p=[plan['choices'][name][j]]*2
        v=lookup[p[0]][item][0]+lookup[p[1]][item][1]
        assert rec['answers'][item]==v
        assert rec['quality']['items'][item]==int(v==y)
    assert rec['quality']['joint']==sum(rec['quality']['items'].values())
    assert rec['visits']=={k:sum(k in chains for chains in table['paths'][name].values())*8 for k in rec['visits']}
print('All choices reconstructed from the original approvals and votes',len(table['proposals'])*160)
