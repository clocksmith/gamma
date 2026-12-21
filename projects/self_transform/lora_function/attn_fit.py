"""Fit reversible functions of Inkling's stored attention weights to an attention LoRA's change, from the weights alone.

usage: attn_fit.py ADAPTER_FOLDER OUT_FOLDER [--bits 1 8] [--threads N] [--functions NAME...]
Runs on Jupiter from a folder holding cpu.py, verified.json, functions.py, compact.py and the adapter loaders, with MODEL set.
For each function in functions.py, one row vector and one column vector per matrix type are shared by the 24 blocks, and each
matrix has one gain: functions.py's STFN file. Neighbouring columns move each other:
    even += gain * r[row] * g[even] * f(odd / sigma),  odd += gain * r[row] * g[odd] * f(new even / sigma)
The fit is alternating least squares on the change itself, D = B @ A, with the curve taken from a fixed grid for each matrix type.
`constant` is the same file with no curve: plain translation. Each file is then written into a float32 copy of the real weights,
the change it really makes is compared with D, and taking it out must restore every bit. The control of equal size is
compact.py's file holding D's strongest directions in the same number of bytes, at each code width.
Reported: the share of D's squared size each file leaves out, as fitted and as written into the weights.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import torch as t

import compact
import cpu
import functions as fn

TYPES = ('q_proj.linear', 'k_proj.linear', 'v_proj.linear', 'o_proj.linear')
GRID = {'constant': [(0., 0.)], 'sine': [(k, 0.) for k in (.5, 1., 1.5, 2., 3.)], 'cosine': [(k, 0.) for k in (.5, 1., 1.5, 2., 3.)],
        **{name: [(k, c) for k in (.5, 1., 1.5, 2., 3.) for c in (0., math.pi/4, math.pi/2)] for name in ('sine_phase', 'sine_of_tanh')},
        **{name: [(k, c) for k in (.5, 1., 1.5, 2., 3.) for c in (0., .5, 1.)] for name in ('tanh_offset', 'arctan_offset')}}


def stored(root):
    """The 96 attention matrices as the engine holds them, float32, read the way cpu.Model reads them."""
    raw = (root/'manifest.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == cpu.PIN
    m = json.loads(raw)
    verified = json.loads(Path('verified.json').read_text())
    assert verified['sha'] == cpu.PIN and verified['blake3'] and verified['shards'] == len(m['shards']) == 282
    out = {}
    for block in range(24):
        for site in TYPES:
            meta = m['tensors'][f'model.layers.{block}.self_attn.{site}.weight']
            assert meta['dtype'] == 'BF16'
            buf = t.empty(meta['size'], dtype=t.uint8)
            target, start = memoryview(buf.numpy()), 0
            for span in meta.get('spans', [meta]):
                sh = m['shards'][span.get('shardIndex', span.get('shard'))]
                with (root/sh['filename']).open('rb') as f:
                    f.seek(span['offset'])
                    assert f.readinto(target[start:start + span['size']]) == span['size']
                start += span['size']
            out[block, site] = buf.view(t.bfloat16).view(meta['shape']).float()
    return out


def partner(w):
    """Each weight's pair: the odd column for an even one and the even column for an odd one."""
    p = t.empty_like(w)
    p[:, ::2], p[:, 1::2] = w[:, 1::2], w[:, ::2]
    return p


def gains(r, g, fd, ff):
    return [float(r @ (a @ g)) / max(float((r*r) @ (b @ (g*g))), 1e-30) for a, b in zip(fd, ff)]


def left_out(r, g, gain, fd, ff, size):
    return sum(size) - sum(2*k*float(r @ (a @ g)) - k*k*float((r*r) @ (b @ (g*g))) for k, a, b in zip(gain, fd, ff))


def als(fd, ff, rounds=30):
    """Shared r and g and one gain a matrix, least squares on sum_b |gain_b * (r g^T) * F_b - D_b|^2."""
    s = sum(fd)
    g = t.ones(s.shape[1])
    for _ in range(8):
        r = s @ g
        r /= r.norm().clamp_min(1e-30)
        g = s.T @ r
        g /= g.norm().clamp_min(1e-30)
    gain = gains(r, g, fd, ff)
    for _ in range(rounds):
        r = sum(k*(a @ g) for k, a in zip(gain, fd)) / sum(k*k*(b @ (g*g)) for k, b in zip(gain, ff)).clamp_min(1e-30)
        r /= r.norm().clamp_min(1e-30)
        g = sum(k*(a.T @ r) for k, a in zip(gain, fd)) / sum(k*k*(b.T @ (r*r)) for k, b in zip(gain, ff)).clamp_min(1e-30)
        g /= g.norm().clamp_min(1e-30)
        gain = gains(r, g, fd, ff)
    return r, g, gain


def fit_type(weights, change, site, name, sigma):
    """The best grid point for one matrix type, then its 1- and 8-bit refits. Returns per-bits factors, gains and left-out sizes."""
    shape = fn.FUNCTIONS[name][0]
    d = [change[b, site] for b in range(24)]
    size = [float((x*x).sum()) for x in d]
    best = None
    for k, c in GRID[name]:
        f = [shape(partner(weights[b, site]) / sigma[b, site], k, c) for b in range(24)]
        fd, ff = [a*x for a, x in zip(f, d)], [a*a for a in f]
        r, g, gain = als(fd, ff)
        miss = left_out(r, g, gain, fd, ff, size)
        if best is None or miss < best[0]:
            best = miss, (k, c), r, g, fd, ff
    miss, curve, r, g, fd, ff = best
    out = dict(curve=curve, size=sum(size), float_left_out=miss, bits={})
    for bits in ARGS.bits:
        rq, gq = fn.quantize(r, bits), fn.quantize(g, bits)
        gain = gains(rq, gq, fd, ff)
        out['bits'][bits] = dict(r=r, g=g, gain=gain, left_out=left_out(rq, gq, gain, fd, ff, size))
    return out


def realized(weights, change, apply):
    """Write a file into float32 copies, compare the change it makes with D, take it out and check every bit."""
    miss = total = 0.
    exact = True
    moved = skipped = 0
    for key, w in weights.items():
        copy = w.clone()
        a, b = apply(copy, key, +1)
        moved, skipped = moved + a, skipped + b
        made = copy.double() - w.double()
        miss += float(((made - change[key].double())**2).sum())
        total += float((change[key].double()**2).sum())
        apply(copy, key, -1)
        exact &= bool(t.equal(copy.view(t.int32), w.view(t.int32)))
    return dict(left_out=miss/total, undo_exact=exact, moved=moved, skipped=skipped)


def main():
    root = Path(os.environ['MODEL'])
    weights = stored(root)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from pack import pairs
    found = pairs(ARGS.adapter)
    assert set(found) == set(weights)
    change = {k: (b.double() @ a.double()).float() for k, (a, b) in found.items()}
    total = sum(float((x.double()**2).sum()) for x in change.values())
    sigma = {k: float(w.std()) for k, w in weights.items()}
    shapes = {f: (weights[0, s].shape[0], weights[0, s].shape[1]) for f, s in enumerate(TYPES)}
    ARGS.out.mkdir(mode=0o700)
    print(json.dumps(dict(event='start', matrices=len(change), change=total, adapter=sha(ARGS.adapter/'adapter_model.safetensors'))), flush=True)
    for name in ARGS.functions:
        fits = {f: fit_type(weights, change, s, name, sigma) for f, s in enumerate(TYPES)}
        shape = fn.FUNCTIONS[name][0]
        for bits in ARGS.bits:
            factors = {f: [fits[f]['bits'][bits]['r'], fits[f]['bits'][bits]['g']] for f in fits}
            curve = {f: fits[f]['curve'] for f in fits}
            gain = {4*b + f: fits[f]['bits'][bits]['gain'][b] for f in fits for b in range(24)}
            sig = {4*b + f: sigma[b, TYPES[f]] for f in fits for b in range(24)}
            blob = fn.pack(name, bits, factors, curve, gain, sig)
            kept = fn.unpack(blob, shapes)
            path = ARGS.out/f'{name}-{bits}.stfn'
            path.write_bytes(blob)

            def apply(w, key, sign, kept=kept, shape=shape):
                block, site = key
                f = TYPES.index(site)
                k, c = kept['curve'][f]
                return fn.apply(w, lambda z, k=k, c=c: shape(z, k, c), *kept['factors'][f], kept['gains'][4*block + f], kept['sigma'][4*block + f], sign)
            written = realized(weights, change, apply)
            print(json.dumps(dict(event='function', name=name, bits=bits, bytes=len(blob), sha=hashlib.sha256(blob).hexdigest(),
                                  curve={TYPES[f]: list(v) for f, v in curve.items()},
                                  float_left_out=sum(v['float_left_out'] for v in fits.values())/total,
                                  fitted_left_out=sum(v['bits'][bits]['left_out'] for v in fits.values())/total,
                                  by_type={TYPES[f]: v['bits'][bits]['left_out']/v['size'] for f, v in fits.items()}, **written)), flush=True)
            for width in (1, 2, 4, 8):
                control, missed = compact.pack(found, len(blob), width)
                edit = compact.unpack(control)

                def place(w, key, sign, edit=edit):
                    if key not in edit:
                        return 0, 0
                    return compact.write(w, edit[key], sign)
                print(json.dumps(dict(event='control', against=f'{name}-{bits}', bits=width, bytes=len(control), directions=sum(len(v[0]) for v in edit.values()),
                                      packed_left_out=missed, **realized(weights, change, place))), flush=True)
    print(json.dumps(dict(event='complete')), flush=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('adapter', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--bits', type=int, nargs='+', default=[1, 8])
    p.add_argument('--threads', type=int, default=4)
    p.add_argument('--functions', nargs='+', default=list(GRID), choices=list(GRID))
    ARGS = p.parse_args()
    t.set_num_threads(ARGS.threads)
    with t.no_grad():
        main()
