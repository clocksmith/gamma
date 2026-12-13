"""Attribute paired losses without modifying the trained model or scoring thresholds."""
import json,math
from pathlib import Path
from score import read_lines,fit_intercept,metrics,decode
from collections import defaultdict

TASKS=['intake','appeal','release']
ARMS=['continued','schedule','svd','both']
ROOT=Path(__file__).resolve().parent
EARLY=ROOT.parents[1]/'inkling_warp_v10'

def sp(x):
    return max(0.,x)+math.log1p(math.exp(-abs(x)))
def average(values):
    values=list(values)
    return math.fsum(values)/len(values)
def decompose(pairs):
    if not pairs or any(not math.isfinite(v) for row in pairs for v in row):
        raise ValueError('need nonempty finite pairs')
    b=fit_intercept([v for row in pairs for v in row])
    def risk(z):
        return average((sp(-p-z)+sp(n+z))/2 for p,n in pairs)
    loss=risk(0.)
    floor=risk(b)
    gap=average(sp((n-p)/2) for p,n in pairs)
    if not (gap<=floor+1e-12 and floor<=loss+1e-12):
        raise ValueError('nonnegative split violated')
    return dict(offset=b,loss=loss,gap=gap,centers=floor-gap,shared=loss-floor)
def outcomes(rows,values):
    pairs=defaultdict(dict)
    for item in rows:
        pair=pairs[item['pair']]
        assert item['gold'] not in pair
        pair[item['gold']]=values[item['id']]
    return [(d['YES'],d['NO']) for d in pairs.values()]
def reduction(start,end):
    keys=['loss','gap','centers','shared']
    changes={k:average(d[k] for d in start)-average(d[k] for d in end) for k in keys}
    total=changes['loss']
    assert math.isclose(total,math.fsum(changes[k] for k in keys[1:]),abs_tol=1e-12)
    return dict(change=changes,share=changes['shared']/total if total>0 else None,
                majority=total>0 and changes['shared']>total/2,
                initial_offset_only=average(d['loss']-d['shared'] for d in start),
                observed_end=average(d['loss'] for d in end))
def validate(reference,states):
    for a in ARMS:
        for step in (0,3,25):
            for t in TASKS:
                for key in ('loss','gap','centers','shared','offset'):
                    x=reference[a][str(step)][t][key]
                    y=states[a][str(step)][t][key]
                    if not math.isclose(x,y,rel_tol=1e-10,abs_tol=1.e-10):
                        raise ValueError(f'Independent mismatch: {a} {step} {t} {key} {x} vs {y}')

def run():
    src=ROOT.parent/'revisit'
    train=decode((EARLY/'train.json').read_text())
    valid=decode((EARLY/'validation.json').read_text())
    verdict=decode((src/'verdict.json').read_text())
    initial=list(read_lines(src/'fits.jsonl'))
    results=list(read_lines(src/'results.jsonl'))
    fit={(r['arm'],r['step'],r['id']):r['margin'] for r in initial}
    val={(r['arm'],r['id']):r['margin'] for r in results}
    assert len(fit)==len(initial)==288 and len(val)==len(results)==256
    states={}
    for a in ARMS:
        states[a]={}
        for step in (0,3,25):
            current={uid:v for (arm,n,uid),v in fit.items() if arm==a and n==step}
            g={}
            for task,items in train.items():
                pairs=outcomes(items,current)
                d=decompose(pairs)
                m=verdict['arms'][a]['fit'][str(step)][task]
                assert math.isclose(d['loss'],m['bce'],abs_tol=1.e-11)
                g[task]=d
            states[a][str(step)]=g
    validate(decode((ROOT/'independent.json').read_text()),states)
    def block(a,n):
        return [states[a][str(n)][task] for task in TASKS]
    base=block('continued',0)
    report={'three':reduction(base,block('continued',3))}
    for arm in ARMS:
        report[arm]=dict(own=reduction(block(arm,0),block(arm,25)),
                         original=reduction(base,block(arm,25)))
    transfer={}
    for a in ARMS:
        transfer[a]={}
        for task,items in valid.items():
            pairs=outcomes(items,{uid:v for (arm,uid),v in val.items() if arm==a})
            offsets=states[a]['25'].get(task)
            stats=metrics(pairs)
            actual=verdict['arms'][a]['validation'][task]
            for key in ('ordered','complete_pairs','correct'):assert stats[key]==actual[key]
            transfer[a][task]=dict(raw=stats,diagnostic=decompose(pairs))
            if offsets:
                b=offsets['offset']
                plus=metrics(pairs,b)
                assert plus['ordered']==stats['ordered']
                transfer[a][task].update(fit_adjusted=plus,offset=b)
    return dict(states=states,changes=report,validation=transfer,independent=True)

if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
