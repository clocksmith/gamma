"""Family 2 as READING.md words it: shares of the summed squared change, in the fit and in the score.  usage: turn.py MODEL OUT.json NAME=ADAPTER..."""
import json, math, sys
from pathlib import Path
import torch as t
from bound import adapter, stored

I = t.eye(2304, dtype=t.float64)


def turn(model, pairs, mode):
    """One G for every matrix that reads the stream: fitted on even blocks, scored on odd. `plant` adds W G0, a rank-2 turn, at 10% of all change."""
    N, C, T = [[t.zeros(2304, 2304, dtype=t.float64) for _ in range(2)] for _ in range(2)] + [[0., 0.]]
    read = {k: v for k, v in pairs.items() if k[1] != 'o'}; W = {}
    for (block, site) in read:
        w = stored(model, block, site).double(); W[block, site] = w[t.randperm(len(w), generator=t.Generator().manual_seed(block))] if mode == 'mixed' else w
    size = {k: float(((b.T @ b)*(a @ a.T)).sum()) for k, (a, b) in read.items()}
    if mode == 'plant':
        x = t.linalg.qr(t.randn(2304, 2, dtype=t.float64, generator=t.Generator().manual_seed(5)))[0]; G0 = x[:, :1] @ x[:, 1:].T - x[:, 1:] @ x[:, :1].T
        G0 *= math.sqrt(.1*sum(size.values())/sum(float((w @ G0).square().sum()) for w in W.values()))
    for k, (a, b) in read.items():
        w, h = W[k], k[0] % 2; n = w.T @ w; c = (w.T @ b) @ a
        if mode == 'plant':
            size[k] += float(2*(c*G0).sum() + (G0*(n @ G0)).sum()); c = c + n @ G0
        N[h] += n; C[h] += c; T[h] += size[k]
    out = {}
    for ridge in (1e-3, 1e-2, 1e-1, 1., 10., 100.):
        G = t.linalg.solve(N[0]+ridge*N[0].trace()/2304*I, C[0]); out[str(ridge)] = [100*float(2*(C[h]*G).sum()-(G*(N[h] @ G)).sum())/T[h] for h in (0, 1)]
    return out


if __name__ == '__main__':
    t.set_num_threads(4); res = {}
    for item in sys.argv[3:]:
        name, folder = item.split('=', 1); pairs = adapter(folder); res[name] = {m: turn(sys.argv[1], pairs, m) for m in ('real', 'mixed', 'plant')}
        print(name, {m: 'even %.2f%%, odd %.4f%%, ridge %s' % (*max(((v[0], v[1], k) for k, v in x.items()), key=lambda y: y[1]),) for m, x in res[name].items()}, '| odd at every ridge, real', [round(v[1], 3) for v in res[name]['real'].values()], flush=True)
    Path(sys.argv[2]).write_text(json.dumps(res))
