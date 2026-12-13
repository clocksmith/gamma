"""Check upper bounds by satisfiability of subsets. No imports from the optimization code."""
from itertools import combinations
from pathlib import Path
import json

def feasible(pairs):
    no=set(x for x,y in pairs)
    yes=set(y for x,y in pairs)
    if no.isdisjoint(yes):return True,True
    # Repeatedly eliminate vertices of indegree zero.
    while pairs:
        dest=set(y for x,y in pairs)
        remaining=[(x,y) for x,y in pairs if x in dest]
        if len(remaining)==len(pairs):return False,False
        pairs=remaining
    return True,False

def check(result):
    edges=result['edges']
    vertices=set(v for e in edges for v in e)
    assert result['signatures']==len(vertices)
    assert result['identical']==sum(x==y for x,y in edges)
    perm=result['order']
    assert set(perm)==vertices and len(perm)==len(vertices)
    assert set(result['cut'])<=vertices and set(result['positive'])<=vertices
    ordered=sum(perm.index(x)<perm.index(y) for x,y in edges)
    complete=sum(x not in result['cut'] and y in result['cut'] for x,y in edges)
    correct=sum((x not in result['positive'])+(y in result['positive']) for x,y in edges)
    assert (ordered,complete,correct)==(result['ordered'],result['complete'],result['correct'])
    assert correct==sum(max(sum(x==v for x,_ in edges),sum(y==v for _,y in edges)) for v in vertices)
    # Smaller subsets cannot contradict an attained maximum. Any larger
    # subset containing a loop fails both tests without constructing a graph.
    clean=[(x,y) for x,y in edges if x!=y]
    assert complete<=ordered<=len(clean)
    tested=0
    for n in range(complete+1,len(clean)+1):
        for subset in combinations(clean,n):
            rank,cut=feasible(subset)
            assert not cut and (not rank or n<=ordered)
            tested+=1
    return tested
if __name__=='__main__':
    cases=json.loads(Path('bounds.json').read_text())
    assert set(cases)=={'S1','S2','S3','S4'}
    counts={}
    for task,arms in cases.items():
        assert set(arms)=={'facts','name','position','name_position','report'}
        assert all(len(a['edges'])==16 for a in arms.values())
        counts[task]={k:check(a) for k,a in arms.items()}
    print(json.dumps(counts,indent=2,sort_keys=True))
