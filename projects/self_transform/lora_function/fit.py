"""Fit each function to the layer changes the installed compact edit really makes. No prompts or answers are loaded.

Twelve training requests fit, the other four choose the step and the start, and the four validation requests only score.
"""
import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import sys
import time

import torch as t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'inkling_warp_v14'))
from common import NAMES, SHAPES, check, emit, read_tensor, runtime, sha
from packet import Engine, decode
import functions as fn


def compare(translation, function):
    """At least 10% less error, decided on the decimal scores as reported. A zero translation error cannot be improved."""
    b, c = Decimal(str(translation)), Decimal(str(function))
    return b > 0 and 10*c <= 9*b, float((b - c) / b) if b > 0 else None


def load(folder, hashes, layers, families, blob, library):
    """Recorded inputs, and outputs from the exact integer change the edit makes to each stored matrix."""
    every = [read_tensor(f'model.layers.{i//4}.{NAMES[i%4]}').contiguous() for i in range(96)]
    chosen = [4*j + f for j in layers for f in families]
    stock = {i: every[i].clone() for i in chosen}
    engine = Engine(library, every)
    moved = engine.apply(blob, 1)
    exact = {i: every[i] - stock[i] for i in chosen}
    engine.apply(blob, -1)
    check(all(t.equal(every[i], stock[i]) for i in chosen), 'undo')
    sites, gap = {}, 0.
    for i in chosen:
        parts = {}
        for split in ('train', 'validation'):
            path = folder / f'{split}-{i}.pt'
            check(sha(path.read_bytes()) == hashes[split, i], 'capture changed')
            x, formula = t.load(path, weights_only=True)
            y = x @ exact[i].T
            gap = max(gap, float((y - formula).square().sum() / y.square().sum()))
            parts[split] = (x, y)
        # capture() saved four requests at a time, so the last quarter of the rows is the last four requests.
        x, y = parts.pop('train')
        check(len(x) == (96 if i//4 in (*range(6), *range(18, 24)) else 288), 'capture rows')
        cut = len(x)*3//4
        parts |= dict(train=(x[:cut], y[:cut]), choose=(x[cut:], y[cut:]))
        w = stock[i]
        sigma = float(w.std())
        sites[i] = dict(**parts, w=w, u=(w[:, ::2]/sigma).contiguous(), v=(w[:, 1::2]/sigma).contiguous(), sigma=sigma)
    emit(event='target', sites=len(sites), pairs=moved, formula_gap=gap)
    return sites


def installed(sites, kept, split):
    """Error of the packed file itself on one unfitted split: install it on a copy of the stock weights and compare outputs."""
    shape = fn.FUNCTIONS[kept['name']][0]
    errors = {}
    for i, gain in kept['gains'].items():
        s, (k, c) = sites[i], kept['curve'][i % 4]
        w = s['w'].clone()
        fn.apply(w, lambda z, k=k, c=c: shape(z, k, c), *kept['factors'][i % 4], gain, kept['sigma'][i], 1)
        x, y = s[split]
        errors[i] = float((x @ (w - s['w']).T - y).square().sum() / y.square().sum())
        fn.apply(w, lambda z, k=k, c=c: shape(z, k, c), *kept['factors'][i % 4], gain, kept['sigma'][i], -1)
        check(t.equal(w, s['w']), 'function undo')
    return errors


def mean(d):
    return math.fsum(d.values()) / len(d)


def fit(name, bits, origin, sites, families, source, steps, seed):
    shape, k0, c0, move_k, move_c = fn.FUNCTIONS[name]
    start = time.perf_counter()
    factors, curve, gains = {}, {}, {}
    for f in families:
        r, g = (t.frombuffer(bytearray(b), dtype=t.int8).float() for b in source.factors[f])
        if origin == 'random':
            r, g = (t.randn(len(v), generator=t.Generator().manual_seed(seed + 10*f + n)) for n, v in enumerate((r, g)))
        factors[f] = [(v / v.square().mean().sqrt()).requires_grad_() for v in (r, g)]
        curve[f] = t.tensor([k0, c0], requires_grad=True)
        own = math.prod(float(t.frombuffer(bytearray(b), dtype=t.int8).float().square().mean().sqrt()) for b in source.factors[f])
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

    errors = held('choose')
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
            errors = held('choose')
            emit(event='step', name=name, bits=bits, origin=origin, step=step, error=mean(errors), seconds=time.perf_counter()-start)
            if mean(errors) < best[0]:
                best = (mean(errors), step, state(), errors)
    error, at, kept, errors = best
    flat = {}
    with t.no_grad():
        for f in families:
            k, c = kept['curve'][f]
            z = shape(sites[next(i for i in sites if i % 4 == f)]['u'], k, c).double()
            flat[f] = float(z.mean().square() / z.square().mean())
    blob = fn.pack(*(kept[k] for k in ('name', 'bits', 'factors', 'curve', 'gains', 'sigma')))
    choose = mean(installed(sites, fn.unpack(blob, SHAPES), 'choose'))
    emit(event='fitted', name=name, bits=bits, origin=origin, estimate=error, choose=choose, start=first, step=at,
         curve=kept['curve'], flat=flat, bytes=len(blob), seconds=time.perf_counter()-start)
    return choose, blob


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('located', type=Path)
    p.add_argument('packet', type=Path)
    p.add_argument('library', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--layers', type=int, nargs='+', default=list(range(24)))
    p.add_argument('--families', type=int, nargs='+', default=[0, 1, 2])
    p.add_argument('--bits', type=int, nargs='+', default=[1, 8])
    p.add_argument('--origins', nargs='+', default=['inherited', 'random'])
    p.add_argument('--names', nargs='+', default=list(fn.FUNCTIONS))
    p.add_argument('--steps', type=int, default=300)
    a = p.parse_args()
    runtime('lora_function_fit', 'recorded layer changes')
    events = [json.loads(x) for x in (a.located / 'events.jsonl').read_text().splitlines()]
    hashes = {(e['split'], e['site']): e['sha'] for e in events if e['event'] == 'target'}
    check(len(hashes) == 144, 'captures')
    blob = a.packet.read_bytes()
    check(sha(blob) == '5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197', 'packet')
    sites = load(a.located, hashes, a.layers, a.families, blob, a.library)
    emit(event='loaded', sites=len(sites), names=a.names, bits=a.bits, steps=a.steps)
    saved = {}
    for bits in a.bits:
        for name in a.names:
            tried = [(*fit(name, bits, origin, sites, a.families, decode(blob), a.steps, 91), origin) for origin in a.origins]
            choose, packed, origin = min(tried, key=lambda z: z[0])
            path = a.out / f'{name}-{bits}.stfn'
            path.write_bytes(packed)
            saved[name, bits] = choose
            emit(event='saved', name=name, bits=bits, origin=origin, choose=choose, bytes=len(packed), sha=sha(path.read_bytes()))
    # Name the winner at each size before any validation error exists, then score every finished file once.
    winner = {}
    for bits in a.bits:
        rivals = [n for n in a.names if n != 'constant']
        if rivals:
            winner[bits] = min(rivals, key=lambda n, bits=bits: saved[n, bits])
            emit(event='winner', bits=bits, name=winner[bits], choose=saved[winner[bits], bits])
    scores = {}
    for name, bits in saved:
        errors = installed(sites, fn.unpack((a.out / f'{name}-{bits}.stfn').read_bytes(), SHAPES), 'validation')
        scores[name, bits] = mean(errors)
        emit(event='scored', name=name, bits=bits, error=scores[name, bits], sites=errors)
    for bits, name in winner.items():
        if ('constant', bits) in scores:
            helps, less = compare(scores['constant', bits], scores[name, bits])
            emit(event='verdict', bits=bits, winner=name, less_error_than_translation=less, decides=bits == 1, nonlinear_helps=helps)
    emit(event='complete', fits=len(saved))
