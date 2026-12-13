"""Audit the development generator via direct rules, independently of the scorer."""
from pathlib import Path
import json,re,itertools
from collections import Counter

def answer(task,s):
    if task=='S1':
        records=[record.split() for record in s.split(', ')]
        return max((int(day),color) for day,color,kind in records if kind=='valid')[1]=='green'
    if task=='S2':
        _,tail=s.split(': ')
        first,n=tail.split(', double ')
        name,x=first.rsplit(' ',1)
        second,v=n.split('.')[0].rsplit(' ',1)
        assert int(v)==2*int(x)>0
        # Every instance claims one independent dimension and twice a dimension.
        # If the two dimensions coincide the unknown second can take 1 or 2.
        return name==second
    if task=='S3':
        edges=[]
        for clause in s.split(', '):
            a,relation,b=clause.split()
            edges.append((a,b) if relation=='before' else (b,a))
        vertices=set(itertools.chain(*edges))
        assert len(vertices)==3
        return any(all(p.index(a)<p.index(b) for a,b in edges) for p in itertools.permutations(vertices))
    assert task=='S4'
    for n in range(16):
        chair=n&1
        others=(n>>1).bit_count()
        assert (chair+others>=3)==bool((chair and others>=2) or others==3)
    return s.count(' yes')>=3 and s.endswith('No veto.')

def calc():
    counts=Counter()
    data=json.loads(Path('data.json').read_text())
    assert len({r['text'] for r in data})==len(data)==256
    for r in data:
        assert answer(r['task'],r['text'])==(r['gold']=='YES'),r
        counts[r['task']+'-'+r['split']]+=1
    return counts
if __name__=='__main__':print(json.dumps(calc(),sort_keys=True))
