"""Explicit post hoc attribution check. No validation labels enter offset estimation."""
import json,math
from pathlib import Path

def root(ms,n_yes):
    # Reference fit using total label count, independently of score.py.
    lo,hi=-100.,100.
    for i in range(80):
        b=(lo+hi)/2
        if sum(1/(1+math.exp(-x-b)) for x in ms)<n_yes:lo=b
        else:hi=b
    return (lo+hi)/2

def study():
    rows=json.loads(Path('data.json').read_text())
    official=json.loads(Path('verdict.json').read_text())
    m={r['id']:r['margin'] for r in map(json.loads,Path('scores.jsonl').read_text().splitlines()) if r['arm']=='q16'}
    result={}
    for task,v in official['tasks'].items():
        fit=[r for r in rows if r['task']==task and r['split']=='fit']
        truth=[r['gold']=='YES' for r in fit]
        margins=[m[r['id']] for r in fit]
        b=root(margins,16)
        assert b==root(margins,sum(truth))==root(margins,sum(not y for y in truth))
        assert abs(v['q16_fit_intercept']-b)<1e-10
        val=[r for r in rows if r['task']==task and r['split']=='val']
        def misses(bias):
            return {r['id'] for r in val if (r['gold']=='YES')!=(m[r['id']]+bias>0)}
        old,new=misses(0),misses(b)
        assert len(val)-len(new)==v['arms']['q16_offset']['correct']
        result[task]=dict(fixed=sorted(old-new),broken=sorted(new-old),intercept=v['q16_fit_intercept'],
                          fit_positive_count=sum(truth),inverted_positive_count=len(truth)-sum(truth))
    print(json.dumps(result,indent=2))
if __name__=='__main__':study()
