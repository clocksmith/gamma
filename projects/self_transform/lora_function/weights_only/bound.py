"""How much of a LoRA's change a function of the stored weights can hold. Weights only.  usage: bound.py MODEL ADAPTER OUT.json [--plant]"""
import json, math, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import torch as t

SITES = {'q': ('wq_du', 'q_proj.linear'), 'k': ('wk_dv', 'k_proj.linear'), 'v': ('wv_dv', 'v_proj.linear'),
         'o': ('wo_ud', 'o_proj.linear'), 'r': ('wr_du', 'relative_position_bias.linear')}
NAME = re.compile(r'layers\.(\d+)\.(?:self_attn|attn)\.([\w.]+)\.lora_([AB])\.weight$')
KIND = {'BF16': t.bfloat16, 'F32': t.float32}
F = {'sin z': lambda z: z.sin(), 'sin 2z': lambda z: (2*z).sin(), 'cos z': lambda z: z.cos(), 'cos 2z': lambda z: (2*z).cos(), 'tanh z': lambda z: z.tanh(), 'z': lambda z: z}


def adapter(folder):
    folder = Path(folder); c = json.loads((folder/'adapter_config.json').read_text()); raw = (folder/'adapter_model.safetensors').read_bytes()
    n = int.from_bytes(raw[:8], 'little'); head = json.loads(raw[8:8+n]); head.pop('__metadata__', None); half = {}
    for key, x in head.items():
        m = NAME.search(key); site = [s for s, v in SITES.items() if m and m[2] in v]
        if len(site) != 1: raise ValueError(key)
        a, b = x['data_offsets']; half[int(m[1]), site[0], m[3]] = t.frombuffer(bytearray(raw[8+n+a:8+n+b]), dtype=KIND[x['dtype']]).view(x['shape']).double()
    out = {(b, s): (half[b, s, 'A'], half[b, s, 'B']*c['lora_alpha']/c['r']) for b, s, h in half if h == 'A'}
    if 2*len(out) != len(half): raise ValueError('halves')
    return out


def stored(model, block, site):
    x = json.loads((Path(model)/'manifest.json').read_text())['tensors'][f'model.layers.{block}.self_attn.{SITES[site][1]}.weight']
    if x['dtype'] != 'BF16': raise ValueError(x)
    parts = x.get('spans') or [dict(shard=x['shard'], offset=x['offset'], size=x['size'])]; raw = bytearray()
    for p in parts:
        with open(Path(model)/f'shard_{p.get("shardIndex", p.get("shard")):05d}.bin', 'rb') as f: f.seek(p['offset']); raw += f.read(p['size'])
    if len(raw) != 2*math.prod(x['shape']): raise ValueError('size')
    return t.frombuffer(raw, dtype=t.bfloat16).view(x['shape']).float()


def strongest(a, b):
    q, r = t.linalg.qr(b); p, w = t.linalg.qr(a.T); u, s, v = t.linalg.svd(r @ w.T); return q @ u, s, v @ p.T


def held(d, f, steps=12):
    """Most of |d|^2 that r_i c_j f_ij holds, by alternating least squares from the top vector of d*f."""
    m, f2 = d*f, f*f; c = t.randn(d.shape[1], generator=t.Generator().manual_seed(7))
    for _ in range(steps): c = m.T @ (m @ c); c /= c.norm()
    for _ in range(4): r = (m @ c)/(f2 @ (c*c)).clamp_min(1e-12); c = (m.T @ r)/(f2.T @ (r*r)).clamp_min(1e-12)
    return float((r @ m @ c)**2/((r*r) @ f2 @ (c*c)))


def step(x, bits):
    if bits == 1: return t.where(x >= 0, 1., -1.).double()
    top = (1 << bits-1)-1; best = None
    for part in t.linspace(.3, 1, 29, dtype=t.float64):
        q = (x/(x.abs().max()*part/top)).round().clamp(-top, top); fit = (q @ x)**2/(q @ q).clamp_min(1e-30)
        if best is None or fit > best[0]: best = fit, q
    return best[1]


def missed(total, terms, u, s, v):
    """Share left out by the best gains; each term is (left factors, right factors) and D = u s v."""
    k = len(terms); n, b = t.zeros(k, k, dtype=t.float64), t.zeros(k, dtype=t.float64)
    for i, (x, y) in enumerate(terms):
        b[i] = (((x.T @ u)*s) * (y.T @ v.T)).sum()
        for j, (p, q) in enumerate(terms): n[i, j] = ((x.T @ p)*(y.T @ q)).sum()
    g = t.linalg.lstsq(n, b[:, None]).solution[:, 0]; return float(total - 2*g @ b + g @ n @ g), g


def plain(u, s, v, total, rank, bits):
    return missed(total, [(step(u[:, i], bits)[:, None], step(v[i], bits)[:, None]) for i in range(min(rank, len(s)))], u, s, v)[0]


def phase(u, s, v, total, count, bits):
    grid, terms = 2*math.pi/(1 << bits), []; g = None
    for _ in range(count):
        L = [u*s] + [-g[i]*x for i, (x, _) in enumerate(terms)]; R = [v.T] + [y for _, y in terms]; L, R = t.cat(L, 1), t.cat(R, 1)
        p, z, q = strongest(R.T, L); b = t.atan2(q[1]*z[1].sqrt(), q[0]*z[0].sqrt())
        for n in range(40):
            a = t.atan2(L @ (R.T @ b.cos()), L @ (R.T @ b.sin())); a = (a/grid).round()*grid
            b = t.atan2(R @ (L.T @ a.cos()), R @ (L.T @ a.sin())); b = (b/grid).round()*grid
        terms.append((t.stack([a.sin(), a.cos()], 1), t.stack([b.cos(), b.sin()], 1))); left, g = missed(total, terms, u, s, v)
    return left


def one(job):
    model, block, site, a, b, plant = job; t.set_num_threads(1)
    w = stored(model, block, site)
    if w.shape != (b.shape[0], a.shape[1]): raise ValueError((block, site, w.shape))
    u, s, v = strongest(a, b); total = float((s*s).sum()); d = (b @ a).float(); z = w/w.std(); mix = t.randperm(len(z), generator=t.Generator().manual_seed(block))
    if plant:
        gen = t.Generator().manual_seed(100+block); f = z.sin()*t.randn(len(z), 1, generator=gen)*t.randn(1, z.shape[1], generator=gen); d = d + f*math.sqrt(.02*total)/f.norm()
    out = dict(block=block, site=site, total=total, top=[float(x) for x in (s*s)[:4]], real={}, mixed={})
    for name, f in F.items():
        x = f(z); x = x-x.mean(); out['real'][name] = held(d, x); out['mixed'][name] = held(d, x[mix])
    out['plain'] = {f'rank {r} at {n} bits': plain(u, s, v, total, r, n) for r, n in ((2, 4), (4, 2), (8, 1))}
    out['phase'] = {f'{c} sines at {n} bits': phase(u, s, v, total, c, n) for c, n in ((2, 4), (4, 2))}
    if w.shape[0] < w.shape[1]:
        q = t.linalg.qr(w.double().T)[0]; out['row space'] = float(((a @ q).T @ (b.T @ b) @ (a @ q)).trace())
    return out


def turn(model, pairs, mixed):
    """One G for every matrix that reads the stream. Even blocks fit it, odd blocks score it. Every matrix counts the same."""
    N, C, T = [t.zeros(2304, 2304, dtype=t.float64) for _ in range(2)], [t.zeros(2304, 2304, dtype=t.float64) for _ in range(2)], [0., 0.]
    for (block, site), (a, b) in pairs.items():
        if site == 'o': continue
        w = stored(model, block, site).double(); w = w[t.randperm(len(w), generator=t.Generator().manual_seed(block))] if mixed else w
        size = float(((b.T @ b)*(a @ a.T)).sum()); h = block % 2; N[h] += w.T @ w/size; C[h] += (w.T @ b) @ a/size; T[h] += 1
    best = {}
    for ridge in (1e-3, 1e-2, 1e-1, 1., 10., 100.):
        G = t.linalg.solve(N[0]+ridge*N[0].trace()/2304*t.eye(2304, dtype=t.float64), C[0])
        best[str(ridge)] = [float((2*(C[h]*G).sum()-(G*(N[h] @ G)).sum())/T[h]) for h in (0, 1)]
    return best


if __name__ == '__main__':
    model, folder, out = sys.argv[1:4]; plant = '--plant' in sys.argv; pairs = adapter(folder)
    with ProcessPoolExecutor(12) as pool: rows = list(pool.map(one, [(model, b, s, x, y, plant) for (b, s), (x, y) in sorted(pairs.items())]))
    t.set_num_threads(12); res = dict(rows=rows)
    if not plant: res['turn'] = dict(real=turn(model, pairs, False), mixed=turn(model, pairs, True))
    Path(out).write_text(json.dumps(res)); S = sum(r['total'] for r in rows); pc = lambda x: f'{100*x/S:.2f}%'
    print(Path(folder).name, 'matrices', len(rows), 'planted' if plant else '')
    print('  one plain direction: first', pc(sum(r['top'][0] for r in rows)), 'second', pc(sum(r['top'][1] for r in rows)), 'third', pc(sum(r['top'][2] for r in rows)))
    for f in F: print(f'  {f:7} real', pc(sum(r['real'][f] for r in rows)), 'rows shuffled', pc(sum(r['mixed'][f] for r in rows)))
    if plant: sys.exit()
    for k in ('plain', 'phase'): print('  left out,', k, {n: pc(sum(r[k][n] for r in rows)) for n in rows[0][k]})
    rs = [r for r in rows if 'row space' in r]; print('  inside the row space of W:', {s: f"{100*sum(r['row space'] for r in rs if r['site']==s)/sum(r['total'] for r in rs if r['site']==s):.1f}%" for s in sorted({r['site'] for r in rs})}, 'by chance k,v 44.4% r 16.7%')
    for k, x in res['turn'].items(): print('  shared turn,', k, {a: [f'{100*z:.2f}%' for z in b] for a, b in x.items()}, '(even blocks fitted, odd blocks scored)')
