"""Recount the cache engineering receipt independently of model files."""
import json,math
from pathlib import Path
rows=[json.loads(s) for s in Path('recurrent/check.jsonl').read_text().splitlines()]
assert [r['event'] for r in rows]==['loaded','fp16','fp16','q16','q16','original','capture','capture_check',
            'derivatives','cached','cache_check','perturbed','cached_perturbed','perturbed_check','passed']
r={x['event']:x for x in rows}
assert r['passed']['fit_steps']==0
pins=[e['sha'] for e in rows if 'sha' in e]
reference=[json.loads(s) for s in Path('trace.jsonl').read_text().splitlines()]
assert pins==[e['sha'] for e in reference if 'sha' in e]
grads=r['derivatives']
terms=grads['gradient_terms']
total=grads['shared']
assert len(terms)==len(grads['adjoints'])==4
sq=sum(terms[i]*terms[j]*grads['cosine'][i][j] for i in range(3) for j in range(3))
assert math.isclose(total,math.sqrt(sq),rel_tol=1.e-4)
# The original trace norms use float32 reductions over 7M entries.
# The derivative cross-check in check.py is per entry, before converting to double.
assert math.isclose(total,r['original']['norms']['17'],rel_tol=.001)
assert math.isclose(terms[3],r['original']['norms']['23'],rel_tol=.001)
assert 0<total<=sum(terms[:3])+1.e-5
assert r['original']['margins']!=r['perturbed']['margins']
for u,p,key in [('original','capture','capture_check'),('original','cached','cache_check'),
                ('perturbed','cached_perturbed','perturbed_check')]:
    a,b=r[u],r[p]
    assert len(a['margins'])==len(b['margins'])==2
    assert set(a['norms'])==set(b['norms'])==set(r[key]['max_gradient_gap'])
    assert all((x>0)==(y>0) and abs(x-y)<=1.e-5 for x,y in zip(a['margins'],b['margins']))
    for site,v in a['norms'].items():
        assert math.isfinite(v) and math.isclose(v,b['norms'][site],abs_tol=1.e-5,rel_tol=1.e-5)
        assert 0<=r[key]['max_gradient_gap'][site]<=1.e-6+v*1.e-5
elapsed={k:x['forward']+x['backward'] for k,x in r.items() if 'forward' in x}
assert all(math.isfinite(v) and v>0 for v in elapsed.values())
print(json.dumps(dict(cache_bytes=grads['cache_bytes'],nodes=r['original']['nodes'],elapsed=elapsed,
    initial_adjoint_ratio=sum(grads['adjoints'][:3])/grads['adjoints'][3],
    shared_parameter_gradient_ratio=total/terms[3],coherence=total/sum(terms[:3]),
    max_margin_gap=max(x['max_margin_gap'] for x in rows if 'max_margin_gap' in x),
    max_gradient_gap=max(max(x['max_gradient_gap'].values()) for x in rows if 'max_gradient_gap' in x)),indent=2))
