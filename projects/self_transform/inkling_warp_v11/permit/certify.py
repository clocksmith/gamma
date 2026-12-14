"""Verify an exact optimal score and exhaustion certificate with integer arithmetic."""
import json,sys
from pathlib import Path
from collections import Counter,defaultdict
def clean(items):
    by=defaultdict(dict)
    assert len(items)==32
    for r in items:
        bits=tuple(map(int,r['cell']))
        assert r['task']=='S3' and len(bits)==4 and set(bits)<={0,1}
        # Sign of the number of dissenting votes against the actual decision.
        label='YES' if sum(bit!=bits[0] for bit in bits[1:])>=2 else 'NO'
        assert label==r['gold'] and label not in by[r['pair']]
        by[r['pair']][label]=bits
    assert len(by)==16 and set(by)==set(range(16))
    cells=Counter(u for a in by.values() for u in a.values())
    assert len(cells)==16 and set(cells.values())=={2}
    return [(by[i]['YES'],by[i]['NO']) for i in range(16)]

def certify(path):
    pairs=clean([r for r in json.loads(Path(path).read_text()) if r['split']=='val'])
    diffs=[tuple(i-j for i,j in zip(p,n)) for p,n in pairs]
    assert all(sum(map(abs,d))==1 for d in diffs)
    # A score containing the four subject facts, a constant, and even any extra
    # scene-specific intercept shared by the two queries has these same gaps.
    waiting=defaultdict(list)
    cuts=[]
    for i,d in enumerate(diffs):
        reverse=tuple(-v for v in d)
        if waiting[reverse]:cuts.append([waiting[reverse].pop(),i])
        else:waiting[d].append(i)
    assert sorted(sum(cuts,[]))==list(range(16))
    assert all(all(a+b==0 for a,b in zip(diffs[i],diffs[j])) for i,j in cuts)
    assert all(sum(abs(d[k]) for d in diffs)==4 for k in range(4))
    weights=[-3,1,1,1]
    def score(u):return sum(x*y for x,y in zip(u,weights))
    ordered=[i for i,(p,n) in enumerate(pairs) if score(p)>score(n)]
    complete=[i for i,(p,n) in enumerate(pairs) if score(p)>1>=score(n)]
    assert len(ordered)==len(complete)==8
    return dict(strict_order_limit=8,complete_limit=8,witness=weights,threshold=1,
                ordered_ids=ordered,complete_ids=complete,contradictions=cuts,gaps=diffs)

if __name__=='__main__':print(json.dumps(certify('data.json'),indent=2))
