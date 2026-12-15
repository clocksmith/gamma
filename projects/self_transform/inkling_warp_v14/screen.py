"""Matched quantization screen. See SCREEN.md for what the metric means."""
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch as t
from common import base, check, emit, raw, read_tensor, runtime, sha

GRID = 1 << 23
RATES = {'q2_post': (.005, .02, .05), 'q2': (.005, .02, .05),
         'rank1': (.01, .03, .08), 'vera': (.08, .25, .5),
         'real': (.01, .03, .08), 'wave_post': (.03, .08, .2),
         'wave': (.03, .08, .2)}


def inputs(m, n, seed):
    t.manual_seed(5000 + seed)
    basis = t.linalg.qr(t.randn(n, 256))[0]
    spectrum = t.arange(1, 257).float().pow(-.55)
    spectrum = spectrum / spectrum.norm() * 16.
    unit = lambda x: x / x.norm(dim=1, keepdim=True)
    prototypes = unit(unit(t.randn(64, 256)) * spectrum @ basis.T)
    out = t.linalg.qr(t.randn(m, 64))[0].T
    noise = lambda k: unit((t.randn(k, 256) * spectrum) @ basis.T)
    def sample(k):
        y = t.arange(k) % 64
        return prototypes[y] + .25 * noise(k), y
    samples = [sample(k) for k in (256, 128, 256)]
    data = [(x, y, noise(256)) for x, y in samples]
    return data, out, t.randn(m, n) / math.sqrt(n), t.randn(n, n) / math.sqrt(n)


def reference(w, r, g, mode, scale, shift, sigma):
    # Integer oracle written independently of the C loop. Pair is skipped as a unit.
    p = w.numpy() * GRID
    a = p.astype(np.int64)
    bad = (a != p) | (np.abs(a) >= 2*GRID) | (p.view('u4') == 0x80000000)
    skip = bad[:, ::2] | bad[:, 1::2]
    lut = np.rint(np.sin(np.arange(1024) * (2 * np.pi / 1024)) * 16384).astype('i8')
    for j in (0, 1):
        partner = a[:, 1-j::2]
        if mode == 1:
            phi = lut[(partner >> shift) % 1024]
        else:
            phi = np.sign(partner) * np.minimum(np.abs(partner)*16384 // sigma, 65536)
        num = r.astype('i8')[:, None] * g[None, j::2] * scale * phi
        delta = np.sign(num) * ((np.abs(num) + 2**28) // 2**29)
        a[:, j::2] += np.where(skip, 0, delta)
    return np.where(skip.repeat(2, axis=1), w.numpy(), a.astype('f4') / np.float32(GRID))


def exact(lib, w, pars, mode, bits):
    (r, sr), (g, sg) = map(base.quant_i8_pack, pars)
    shift, _ = base.pick_lut_shift_q23(float(w.std()))
    sigma = round(float(w.std()) * GRID)
    scale = round(sr * sg * (1 << bits))
    site = base.BHLProgramSite(0, *w.shape, mode, 1, shift, sigma, scale, r, g)
    live = w.clone()
    try:
        _, skipped = site.apply(lib, live, 1)
    except RuntimeError as err:
        if 'rc=-2)' not in str(err):
            raise
        check(sha(raw(live)) == sha(raw(w)), 'rejection mutated buffer')
        oracle = reference(w, r, g, mode, scale, shift, sigma)
        peak = float(np.max(np.abs(oracle)))
        check(peak >= 2, 'unexplained kernel rejection')
        return None, dict(rejected='range', gain=scale, peak=peak, unchanged=True)
    oracle = reference(w, r, g, mode, scale, shift, sigma)
    check(sha(raw(live)) == sha(raw(oracle)), 'integer oracle disagreed')
    d = live - w
    stats = dict(changed=int(t.count_nonzero(d)), skipped=skipped, gain=scale,
                 active=sha(raw(live)), relative=float(d.norm() / w.norm()))
    site.apply(lib, live, -1)
    check(sha(raw(live)) == sha(raw(w)), 'FP32 mismatch')
    check(t.equal(live.bfloat16().view(t.int16), w.bfloat16().view(t.int16)), 'BF16 mismatch')
    return d, stats


def study(lib, name, seed, steps):
    w = read_tensor('model.layers.11.' + name)
    m, n = w.shape
    sigma = float(w.std())
    _, period = base.pick_lut_shift_q23(sigma)
    data, out, bv, av = inputs(m, n, seed)
    splits = [(x, x @ w.T, y, z, (z @ w.T).norm()) for x, y, z in data]
    emit(event='start', site=name, seed=seed, source=sha(raw(w)), period_sigma=period/sigma,
         inputs=[sha(raw(x)) for x, _b, _y, _z, _n in splits])

    def loss(fn, split):
        x, y0, y, z, norm = split
        pred = (y0 + fn(x)) @ out.T * 20
        ce = t.nn.functional.cross_entropy(pred, y)
        drift = fn(z).norm() / norm
        return ce + drift.square(), ce, drift, (pred.argmax(1) == y).float().mean()

    for method, rates in RATES.items():
        begin = time.monotonic()
        kind = method.split('_')[0]
        best = math.inf
        for rate in rates:
            t.manual_seed(77 + seed)
            if kind in ('rank1', 'q2'):
                k = 1 if kind == 'rank1' else 4
                a, b = t.zeros(m, k), t.randn(k, n)*.01
            elif kind == 'vera':
                a, b = t.zeros(m), t.ones(n)*.05
            else:
                a, b = t.ones(m)*.1, t.zeros(n)
            opt = t.optim.Adam([a.requires_grad_(), b.requires_grad_()], lr=rate)
            def make(a, b, train):
                if not train or not method.endswith('_post'):
                    q = base.quant_i2_ste if kind == 'q2' else base.quant_i8_ste
                    a, b = q(a), q(b)
                if kind == 'vera':
                    return lambda x: (((x @ av.T) * b) @ bv.T) * a
                if kind in ('rank1', 'q2'):
                    if method == 'q2_post':
                        delta = a @ b
                        return lambda x: x @ delta.T
                    return lambda x: (x @ b.T) @ a.T
                def phi(v):
                    if kind == 'wave':
                        return t.sin((2 * math.pi) * v / period)
                    return (v / sigma).clamp(-4, 4)
                u, v = w[:, ::2], w[:, 1::2]
                u2 = u + (a[:, None] * b[None, ::2]) * phi(v)
                v2 = v + (a[:, None] * b[None, 1::2]) * phi(u2)
                delta = t.stack((u2 - u, v2 - v), dim=2).reshape(m, n)
                return lambda x: x @ delta.T
            for step in range(steps):
                opt.zero_grad(set_to_none=True)
                value, *_ = loss(make(a, b, True), splits[0])
                value.backward()
                opt.step()
            with t.no_grad():
                score = float(loss(make(a, b, False), splits[1])[0])
                if score < best:
                    best, pars, lr = score, (a.detach().clone(), b.detach().clone()), rate
        check(math.isfinite(best), 'no valid fit')
        for bits in ([23, 38] if method == 'wave_post' else [38] if kind in ('real', 'wave') else [None]):
            stats = {}
            with t.no_grad():
                if bits is not None:
                    delta, stats = exact(lib, w, pars, 1 if kind == 'wave' else 2, bits)
                    if delta is None:
                        emit(event='reject', site=name, seed=seed, arm=method, bits=bits,
                             val=best, lr=lr, **stats)
                        continue
                    fn = lambda x: x @ delta.T
                else:
                    fn = make(*pars, False)
                obj, ce, drift, acc = map(float, loss(fn, splits[2]))
            emit(event='score', site=name, seed=seed, arm=method, bits=bits, lr=lr,
                 val=best, objective=obj, ce=ce, drift=drift, accuracy=acc,
                 seconds=round(time.monotonic()-begin, 3), **stats)


if __name__ == '__main__':
    runtime('st14_screen', 'SCREEN.md')
    library = Path(sys.argv[1]).resolve()
    emit(event='code', library=sha(library.read_bytes()), script=sha(Path(__file__).read_bytes()))
    c = base.load_bhl_lib(str(library))
    for site in ('self_attn.k_proj.linear.weight', 'mlp.gate.weight'):
        for seed in (10, 11, 12):
            study(c, site, seed, 150)
