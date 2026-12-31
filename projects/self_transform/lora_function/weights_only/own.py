"""Weights only, no model run. Two questions about composed functions of the stored weights.
1. `code`: a LoRA direction c is stored as numbers. Does it take fewer bits when written in directions computed from the model's own weights (W'W and the like), which cost nothing to store?
2. `turn`: after the plain cut r2b4, how much more does a turn hold, where each weight moves by r_i c_j times its neighbour's weight?
usage: own.py MODEL OUT.npz OUT.json NAME=ADAPTER ..."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import torch as t
sys.path[:0] = [str(Path(__file__).resolve().parent.parent)]
from bound import SITES, adapter, held, step, stored, strongest

FROZEN = 'model.layers.%d.self_attn.o_proj.gate_proj.weight'


def named(model, name):
    x = json.loads((Path(model)/'manifest.json').read_text())['tensors'][name]; raw = bytearray()
    for p in x.get('spans') or [dict(shard=x['shard'], offset=x['offset'], size=x['size'])]:
        with open(Path(model)/f'shard_{p.get("shardIndex", p.get("shard")):05d}.bin', 'rb') as f: f.seek(p['offset']); raw += f.read(p['size'])
    return t.frombuffer(raw, dtype=t.bfloat16).view(x['shape']).float()


def basis(g):
    """Directions of a Gram matrix, strongest first."""
    return t.linalg.eigh(g.double()/g.diagonal().double().mean())[1].flip(1)


@t.no_grad()
def block(job):
    model, b, pairs = job; t.set_num_threads(4); adapters = {n: adapter(p) for n, p in pairs}; W = {s: stored(model, b, s) for s in SITES}; G = t.Generator().manual_seed(b); out, turn = {}, {}
    wide = {s: (w.T @ w if s != 'o' else w @ w.T) for s, w in W.items()}; wide = {s: g/g.diagonal().mean() for s, g in wide.items()}; total = sum(wide.values())
    f = named(model, FROZEN % b); B = {'frozen': basis(f.T @ f), 'random': t.linalg.qr(t.randn(2304, 2304, generator=G, dtype=t.float64))[0]}
    for s in SITES: B['own', s] = basis(wide[s]); B['others', s] = basis(total-wide[s]); B['head', s] = basis(W[s] @ W[s].T if s != 'o' else W[s].T @ W[s])
    for name, lora in adapters.items():
        for s in SITES:
            if (b, s) not in lora: continue
            u, z, v = strongest(*lora[b, s]); u, v = u[:, :2], v[:2].T; d, h = (v, u) if s != 'o' else (u, v)  # d: residual side, h: head side
            w = W[s]; norm = lambda x: x.double().square().sum(0)
            put = lambda key, x: out.__setitem__('|'.join((name, str(b), s, key)), (x**2*len(x)).T.float().numpy())
            put('d own', B['own', s].T @ d); put('d others', B['others', s].T @ d); put('d frozen', B['frozen'].T @ d); put('d random', B['random'].T @ d); put('d plain', d)
            put('d by norm', d[norm(w if s != 'o' else w.T).argsort(descending=True)]); put('h own', B['head', s].T @ h); put('h plain', h); put('h by norm', h[norm(w.T if s != 'o' else w).argsort(descending=True)])
            if b % 3 == 0:
                U, Z, V = strongest(*lora[b, s]); full = (U*Z) @ V; k = [(step(U[:, i], 4), step(V[i], 4)) for i in range(2)]
                m = t.stack([t.outer(x, y).flatten() for x, y in k], 1); g = t.linalg.solve(m.T @ m, m.T @ full.flatten()); rest = (full-(m @ g).view_as(full)).float(); all2 = float(full.square().sum())
                p = t.empty_like(w); p[:, ::2] = -w[:, 1::2]; p[:, 1::2] = w[:, ::2]; q = p.flatten()[t.randperm(p.numel(), generator=G)].view_as(p); one = t.ones_like(p)
                turn['|'.join((name, str(b), s))] = [float(rest.double().square().sum())/all2, *[held(rest, x)/all2 for x in (p, q, one)]]
    return out, turn


if __name__ == '__main__':
    model, npz, js, *pairs = sys.argv[1:]; pairs = [tuple(x.split('=')) for x in pairs]; out, turn = {}, {}
    with ProcessPoolExecutor(6) as pool:
        for a, c in pool.map(block, [(model, b, pairs) for b in range(24)]): out.update(a); turn.update(c)
    np.savez(npz, **out); Path(js).write_text(json.dumps(turn)); print(len(out), len(turn))
