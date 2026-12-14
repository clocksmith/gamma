"""Branchwise semantic grading from the saved inert trees alone."""
from __future__ import annotations
import itertools,json,sys
from collections import Counter
from pathlib import Path
from policy_audit import expected,rows
from audit_functions import read,need,evaluate

DOMAIN=tuple(itertools.product(range(-2,7),repeat=2))
BUCKETS=tuple(tuple((x,y) for x,y in DOMAIN if (x<0)+(y<0)==b) for b in range(3))
NAMES=(('larger','smaller','difference','sum'),('suppress','available','review','zero'),('neither',))
LENGTH=(49,28,4)


def rule(a,b):
    return tuple(tuple(expected(pair,a,b)[1] for pair in bucket) for bucket in BUCKETS)


def dictionary():
    cells=[rule(i,j) for i in range(4) for j in range(4)]
    lookup=[{cells[k][0]:NAMES[0][k//4] for k in range(0,16,4)},
            {cells[k][1]:NAMES[1][k] for k in range(4)},
            {cells[0][2]:NAMES[2][0]}]
    need(len(set(cells))==16 and [len(d) for d in lookup]==[4,4,1],'signatures')
    need(tuple(map(len,BUCKETS))==LENGTH,'grid')
    return lookup


def actual(record,version):
    tree=record[version]
    if not record['ended'] or not tree['valid']:return None
    return tuple(tuple(evaluate(tree['tree'],dict(a=a,b=b)) for a,b in group) for group in BUCKETS)


def identify(result,lookup):
    if result is None:return ['invalid']*3
    return [m.get(s,'other') for s,m in zip(result,lookup,strict=True)]


def check_one(group,scored,lookup,version):
    behavior={k:identify(actual(item,version),lookup) for k,item in scored.items()}
    truth=rows()[group]
    total=0
    hist=[]
    for key,v in behavior.items():
        i,j=truth[key]
        goal=[NAMES[0][3 if i is None else i]]
        if j is not None:goal.extend([NAMES[1][j],NAMES[2][0]])
        hits=[a==b for a,b in zip(v,goal)]
        indicator='correct' if version=='raw' else 'recoverable'
        need(all(hits)==scored[key][indicator],'program classification')
        total+=all(hits)
        hist.append(hits)
    return dict(labels=behavior,
        frequencies=[dict(Counter(r[j] for r in behavior.values())) for j in range(3)],
        partial=[sum(x) for x in zip(*hist)],full=total)


def together(whole,missing,version,truth):
    ok=[]
    legal=[]
    for key in truth:
        x=actual(whole[key],version)
        y=actual(missing[key],version)
        if x is None or y is None:continue
        legal.append(key)
        assembled=(x[0],y[1],y[2])
        if assembled==rule(*truth[key]):ok.append(key)
    return dict(both_accepted=sorted(legal),complete=sorted(ok))


def analyze(folder,tags,pairs):
    lookup=dictionary()
    records={k:read(folder/(k+'-judged.json')) for k in tags}
    times={k:read(folder/(k+'.json'))['seconds'] for k in tags}
    check={}
    for version in ('raw','normalized'):
        results={k:check_one(k.split('-')[0],v,lookup,version) for k,v in records.items()}
        combined={}
        for prefix,a,b in pairs:
            z=records[a]
            y=records[b]
            combined[prefix]=dict(forward=together(z,y,version,rows()['AB']),
                                  swapped=together(y,z,version,rows()['AB']),
                                  seconds=times[a]+times[b])
        check[version]=dict(arms=results,external=combined)
    return check


if __name__=='__main__':
    from policy_audit import ARMS
    print(json.dumps(analyze(Path(sys.argv[1]),ARMS,[('lora','AB-lora-A','AB-lora-B')]),sort_keys=True,indent=1))
