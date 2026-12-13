"""Validate the development-only latent truth annotations and record the coverage."""
from pathlib import Path
import json,collections
data=json.loads(Path('data.json').read_text())
out={}
for k in ('S1','S2','S3','S4'):
    for split,n in (('fit',24),('val',16)):
        items=[r for r in data if r['task']==k and r['split']==split]
        edges=collections.Counter()
        cells=collections.Counter()
        for i in range(n):
            group=[r for r in items if r['pair']==i]
            assert len(group)==2 and set(r['gold'] for r in group)=={'YES','NO'}
            for r in group:
                s=r['cell']
                if k=='S1':b=s in ('10','01')
                if k=='S2':b=sum(map(int,s))==2
                if k=='S3':b=s in ('1','3')
                if k=='S4':
                    b=False
                    for ch in s:
                        if ch=='1':b=not b
                assert b==(r['gold']=='YES')
                cells[s]+=1
            edges['-'.join(sorted(r['cell'] for r in group))]+=1
        if k=='S1':assert len(edges)==4 and set(edges.values())=={n//4}
        out[f'{k}-{split}']=dict(cells=cells,contrasts=edges)
print(json.dumps(out,indent=2,sort_keys=True))
