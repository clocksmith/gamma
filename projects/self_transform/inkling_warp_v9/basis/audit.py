"""Check recurrent-use counts, gradient checks, and the optimistic joint fit."""
from pathlib import Path
import json,ast
import math

raw=Path('basis/probe.log').read_text().splitlines()
assert len(raw)==18
models={}
for line in raw:
    if line.startswith('cosine '):
        _,name,value,records=line.split(' ',3)
        checks=ast.literal_eval(records)
        assert len(checks)==4 and max(checks.values())<.000003
        assert float(value)>.997 and name in ('missing','time')
        continue
    label,tokens,margin,grad=line.split(' ',3)
    assert label not in models and 0<int(tokens)<145 and math.isfinite(float(margin))
    values=ast.literal_eval(grad.rsplit(' ',1)[0])
    assert len(values)==4 and all(x>=0 and math.isfinite(x) for x in values)
    models[label]=values
expected={r['id'] for r in json.load(open('../inkling_warp_v8/cases.json')) if r['t'] in ('missing','time') and r['part']=='fit'}
assert models.keys()==expected
banks=json.load(open('basis/capture.json'))
out=[]
for site in ('17','23'):
    for task in ('missing','time'):
        key=task+'-'+site
        for name,r in banks.items():
            if key not in r['indices']:continue
            inds=r['indices'][key]
            assert len(inds)==len(set(inds))==24 and min(inds)>=0 and max(inds)<r['atoms']
        def best(scope):
            return max((r['energy']['24'][key],name) for name,r in banks.items() if name.startswith(scope+'/'))
        x,dx=best(site)
        y,dy=best('output')
        # For a normalized rank-one map the residual against its projection
        # onto the Cartesian product of two fixed spans is 1 - x*y.
        out.append(dict(site=int(site),task=task,input_bank=dx,input_capture=x,output_bank=dy,
                        output_capture=y,projected_outer_energy=x*y,qualified=min(x,y)>=.85))
assert not any(entry['qualified'] for entry in out)
print(json.dumps(out,indent=2))
