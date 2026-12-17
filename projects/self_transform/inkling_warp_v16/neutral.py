"""Secondary diagnostic. Remove the dependence on class frequency from the index."""
from collections import defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np
from lexical import answers, neighbors
from chronology import order,packed


def predict(examples,current):
    a,v=neighbors(examples,current)
    if not a:
        return dict.fromkeys(('centroid','max','balanced','calibrated'), '00')
    dist=v[-1,:-1]
    guess={name:[] for name in ('centroid','max','balanced','calibrated')}
    for j in range(2):
        y=np.array([int(r['after'][j]) for r in examples])
        means=[np.mean(dist[y==k]) if np.any(y==k) else 0 for k in (0,1)]
        top=[np.max(dist[y==k],initial=0) for k in (0,1)]
        guess['centroid'].append(means[1]-means[0])
        guess['max'].append(top[1]-top[0])
        Y=2*y-1
        weights=1/np.bincount(y)[y]*len(y)/2
        # Fit and cross-calibrate with no access to the final labels.
        G=v[:-1,:-1]
        A=np.linalg.inv(G + np.diag(.25/weights))
        z=A@Y
        score=dist@z
        guess['balanced'].append(score)
        pred=Y-z/np.diag(A)
        # Clamp the calibration to a positive slope. A short series should
        # shrink toward equal costs rather than treating text as anti-evidence.
        bias=(Y-pred).sum()/(len(Y)+12)
        guess['calibrated'].append(score+bias)
    return {k:answers(x) for k,x in guess.items()}


def run(stream):
    bank=defaultdict(list)
    results=defaultdict(dict)
    times={}
    for r,(turn,job,i) in zip(stream,order(),strict=True):
        assert (r['id'],r['job'],r['turn'])==(i,job,turn)
        t=perf_counter_ns()
        for method,pred in predict(bank[job],r['text']).items():
            results[method][i]=pred
        if 'after' in r:bank[job].append(r)
        times[i]=perf_counter_ns()-t
    return results,times


if __name__=='__main__':
    source,target=map(Path,sys.argv[1:])
    out,times=run(json.loads(source.read_bytes()))
    target.mkdir(exist_ok=False)
    (target/'predictions.json').write_bytes(packed(out))
    (target/'ns.json').write_bytes(packed(times))
    print(sum(times.values())/1e6,'ms')
