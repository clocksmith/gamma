"""Could reweighting a stored matrix's own directions make the compact edit's change? An upper bound, not a fit.

For W = U S V', any function of the singular values changes the output by a weighted sum of (x v_i) u_i'. The u_i are
orthogonal, so the best free weight for every direction has a closed form. No packed file could store or beat these
1,024 weights per matrix. The validation requests are not read into any number here.
"""
import argparse
import json
from pathlib import Path

import torch as t

from fit import check, emit, load, mean, runtime, sha

p = argparse.ArgumentParser()
p.add_argument('located', type=Path)
p.add_argument('packet', type=Path)
p.add_argument('library', type=Path)
p.add_argument('--layers', type=int, nargs='+', required=True)
p.add_argument('--families', type=int, nargs='+', required=True)
p.add_argument('--shuffles', type=int, default=20)
a = p.parse_args()
runtime('lora_function_spectrum', 'recorded layer changes')
events = [json.loads(x) for x in (a.located / 'events.jsonl').read_text().splitlines()]
hashes = {(e['split'], e['site']): e['sha'] for e in events if e['event'] == 'target'}
blob = a.packet.read_bytes()
check(sha(blob) == '5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197', 'packet')
sites = load(a.located, hashes, a.layers, a.families, blob, a.library)


def bound(s, u, v):
    """Error left on the fitted rows with every weight free, and on the four held requests with those same weights."""
    (x, y), (hx, hy) = s['train'], s['choose']
    m, n = x @ v.T, y @ u
    c = (m*n).sum(0) / m.square().sum(0).clamp_min(1e-30)
    fitted = (n - m*c).square().sum() / y.square().sum()
    held = (hy @ u - (hx @ v.T)*c).square().sum() / hy.square().sum()
    return float(fitted), float(held)


gen = t.Generator().manual_seed(92)
table = {k: {} for k in ('fitted', 'held', 'shuffled')}
for i, s in sites.items():
    s = dict(train=[z.double() for z in s['train']], choose=[z.double() for z in s['choose']], w=s['w'].double())
    u, sv, v = t.linalg.svd(s['w'], full_matrices=False)
    check(u.shape[0] == u.shape[1] and float((u*sv @ v - s['w']).abs().max()) < 1e-9, 'decomposition')
    table['fitted'][i], table['held'][i] = bound(s, u, v)
    table['shuffled'][i] = sum(bound(s, u, v[t.randperm(len(v), generator=gen)])[0] for _ in range(a.shuffles)) / a.shuffles
    emit(event='site', site=i, rows=len(s['train'][0]), directions=len(v), **{k: d[i] for k, d in table.items()})
emit(event='complete', sites=len(sites), **{k: mean(d) for k, d in table.items()})
