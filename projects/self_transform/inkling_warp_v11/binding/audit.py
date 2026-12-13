"""Check role and class balance from sentences, with no reference to the template builder."""
from pathlib import Path
import json
from collections import Counter
data=json.loads(Path('data.json').read_text())
out={}
for task in ('S1','S2','S3','S4'):
    seen=set()
    for split,n in [('fit',24),('val',16)]:
        rows=[r for r in data if r['task']==task and r['split']==split]
        assert len(rows)==n*2
        count=Counter()
        first=Counter()
        for pair in range(n):
            group=[r for r in rows if r['pair']==pair]
            assert {r['gold'] for r in group}=={'YES','NO'} and len(group)==2
            a,b=[r['text'].rsplit(' Decide for ',1) for r in group]
            assert a[0]==b[0] and a[1]!=b[1]
            names=[v[1][:-1] for v in (a,b)]
            assert all(name in a[0] for name in names)
            first[group[names.index(min(names,key=a[0].index))]['gold']]+=1
            for r,name in zip(group,names):
                count[(name,r['gold'])]+=1
        assert set(first.values())=={n//2} and len(first)==2
        assert set(count.values())=={n//4} and len(count)==8
        roles={name for name,label in count}
        assert not roles&seen
        seen|=roles
        out[f'{task}-{split}']={'count':{' '.join(k):v for k,v in count.items()},'first':first}
print(json.dumps(out,indent=2,sort_keys=True))
