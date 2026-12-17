"""Descriptive ceilings on this development recording. They are impossible selection rules at test time."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

from adjudicate import CHECKS

ROOT=Path(__file__).resolve().parent


def analyze(truth,decisions):
    # Score complete response options as they were observed, including any effects
    # of earlier questions in a prompt. No new choice is fed back into subsequent steps.
    keys=sorted(truth)
    assert all(rows.keys()==truth.keys() for rows in decisions.values())
    def mask(name,i):
        return sum((decisions[name][k][i]==truth[k][i]) << j for j,k in enumerate(keys))
    masks={name:[mask(name,i) for i in range(4)] for name in decisions}
    def count(a,b,c,d):
        return (masks[a][0]&masks[b][1]&masks[c][2]&masks[d][3]).bit_count()
    def bound(names):
        # A hindsight rule shares its choice for a check across all records.
        combinations=product(sorted(names),repeat=4)
        counts=Counter(count(*c) for c in combinations)
        best=max(counts)
        return dict(arms=sorted(names),fixed_each=max(count(*([k]*4)) for k in names),
                    best_posthoc=best,num_equal=counts[best],examined=sum(counts.values()),
                    intact_oracle=sum(any(decisions[n][i]==truth[i] for n in names) for i in keys),
                    separate_oracle=sum(all(any(decisions[n][i][j]==truth[i][j] for n in names)
                                            for j in range(4)) for i in keys))
    groups={'prompts':['plain','fixed','retrieve','suffix'],
            'ordinary':['plain','fixed','retrieve','suffix','code','near1','near3','near5'],
            'learned':['prelude','one','two','three','coda','depth','mean','concat','selected','difference'],
            'all':sorted(decisions)}
    result={'hindsight':{k:bound(v) for k,v in groups.items()},'errors':{}}
    for name,v in decisions.items():
        missed=Counter(sum(c!=j for c,j in zip(v[k],truth[k],strict=True)) for k in keys)
        counts={tag:dict(Counter(truth[k][j]+v[k][j] for k in keys)) for j,tag in enumerate(CHECKS)}
        result['errors'][name]={'wrong_checks_per_case':dict(missed),'reference_then_guess':counts}
    return result


if __name__=='__main__':
    y=json.loads((ROOT/'judge.json').read_bytes())
    x=json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(analyze(y,x),indent=2,sort_keys=True))
