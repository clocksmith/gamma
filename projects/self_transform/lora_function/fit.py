"""Fit each function to the recorded layer changes of the compact edit. No model, prompts or answers are loaded."""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import torch as t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'inkling_warp_v14'))
from common import NAMES, SHAPES, check, emit, read_tensor, runtime, sha
from packet import decode
import functions as fn


def load(folder, hashes, layers, families):
    sites = {}
    for i in (4*j + f for j in layers for f in families):
        parts = []
        for split in ('train', 'validation'):
            path = folder / f'{split}-{i}.pt'
            check(sha(path.read_bytes()) == hashes[split, i], 'capture changed')
            parts.append(t.load(path, weights_only=True))
        w = read_tensor(f'model.layers.{i//4}.{NAMES[i%4]}')
        sigma = float(w.std())
        sites[i] = dict(train=parts[0], validation=parts[1], u=(w[:, ::2]/sigma).contiguous(),
                        v=(w[:, 1::2]/sigma).contiguous(), sigma=sigma)
    return sites


def fit(name, bits, sites, families, source, steps, seed):
    shape, k0, c0, move_k, move_c = fn.FUNCTIONS[name]
    start = time.perf_counter()
    factors, curve, gains = {}, {}, {}
    for f in families:
        r, g = (t.frombuffer(bytearray(b), dtype=t.int8).float() for b in source.factors[f])
        factors[f] = [(v / v.square().mean().sqrt()).requires_grad_() for v in (r, g)]
        curve[f] = t.tensor([k0, c0], requires_grad=True)
        own = float(r.square().mean().sqrt() * g.square().mean().sqrt())
        for i in sites:
            if i % 4 == f:
                gains[i] = source.sites[i][0] / 2**38 * own
    unit = dict(gains)
    beta = t.ones(len(sites), requires_grad=True)
    place = {i: n for n, i in enumerate(sites)}
    codes = [v for pair in factors.values() for v in pair]
    groups = [dict(params=codes, lr=.02), dict(params=[beta], lr=.05)]
    if move_k or move_c:
        groups.append(dict(params=list(curve.values()), lr=.02))
    opt = t.optim.Adam(groups)
    gen = t.Generator().manual_seed(seed)

    def change(i, split):
        s = sites[i]
        r, g = (fn.Straight.apply(v, bits) for v in factors[i % 4])
        k, c = curve[i % 4]
        out = fn.response(s[split][0], s['u'], s['v'], lambda z: shape(z, k, c), r, g, unit[i]*beta[place[i]])
        return (out - s[split][1]).square().sum() / s[split][1].square().sum()

    # Set each family's overall size first, so a function with a small mean does not start far away.
    with t.no_grad():
        for i in sites:
            s = sites[i]
            r, g = (fn.quantize(v, bits) for v in factors[i % 4])
            k, c = curve[i % 4]
            out = fn.response(s['train'][0], s['u'], s['v'], lambda z, k=k, c=c: shape(z, k, c), r, g, unit[i])
            beta[place[i]] = float((out*s['train'][1]).sum() / out.square().sum().clamp_min(1e-12))

    def held(split):
        with t.no_grad():
            return {i: float(change(i, split)) for i in sites}

    def state():
        return dict(name=name, bits=bits, factors={f: [v.detach().clone() for v in p] for f, p in factors.items()},
                    curve={f: v.detach().tolist() for f, v in curve.items()},
                    gains={i: unit[i]*float(beta[place[i]]) for i in sites}, sigma={i: sites[i]['sigma'] for i in sites})

    def mean(d):
        return math.fsum(d.values()) / len(d)
    errors = held('validation')
    best = (mean(errors), 0, state(), errors)
    first = best[0]
    ids = list(sites)
    for step in range(1, steps + 1):
        rate = .5*(1 + math.cos(math.pi*step/steps))
        for group, lr in zip(opt.param_groups, (.02, .05, .02), strict=False):
            group['lr'] = lr*rate
        opt.zero_grad(set_to_none=True)
        for n in t.randperm(len(ids), generator=gen)[:18].tolist():
            (change(ids[n], 'train') / 18).backward()
        for f in families:
            if curve[f].grad is not None:
                curve[f].grad *= t.tensor([float(move_k), float(move_c)])
        opt.step()
        if step % 50 == 0 or step == steps:
            errors = held('validation')
            emit(event='step', name=name, bits=bits, step=step, error=mean(errors), seconds=time.perf_counter()-start)
            if mean(errors) < best[0]:
                best = (mean(errors), step, state(), errors)
    error, at, kept, errors = best
    flat = {}
    with t.no_grad():
        for f in families:
            k, c = kept['curve'][f]
            z = shape(sites[next(i for i in sites if i % 4 == f)]['u'], k, c).double()
            flat[f] = float(z.mean().square() / z.square().mean())
    rows, columns = zip(*(SHAPES[f] for f in families), strict=True)
    emit(event='fitted', name=name, bits=bits, error=error, start=first, step=at, curve=kept['curve'], flat=flat,
         bytes=fn.size(len(sites), rows, columns, bits), sites=errors, seconds=time.perf_counter()-start)
    return kept


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('located', type=Path)
    p.add_argument('packet', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--layers', type=int, nargs='+', default=list(range(24)))
    p.add_argument('--families', type=int, nargs='+', default=[0, 1, 2])
    p.add_argument('--bits', type=int, nargs='+', default=[8, 1])
    p.add_argument('--names', nargs='+', default=list(fn.FUNCTIONS))
    p.add_argument('--steps', type=int, default=300)
    a = p.parse_args()
    runtime('lora_function_fit', 'recorded layer changes')
    events = [json.loads(x) for x in (a.located / 'events.jsonl').read_text().splitlines()]
    hashes = {(e['split'], e['site']): e['sha'] for e in events if e['event'] == 'target'}
    check(len(hashes) == 144, 'captures')
    blob = a.packet.read_bytes()
    check(sha(blob) == '5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197', 'packet')
    sites = load(a.located, hashes, a.layers, a.families)
    emit(event='loaded', sites=len(sites), names=a.names, bits=a.bits, steps=a.steps)
    for bits in a.bits:
        for name in a.names:
            kept = fit(name, bits, sites, a.families, decode(blob), a.steps, 91)
            path = a.out / f'{name}-{bits}.pt'
            t.save(kept, path)
            emit(event='saved', name=name, bits=bits, sha=sha(path.read_bytes()))
    emit(event='complete', fits=len(a.bits)*len(a.names))
