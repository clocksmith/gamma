"""Train five 612-byte edits of the value matrices on the task. They differ only in what they do with an earlier reading.

out += r * h(c, s)   c = x @ g, s = the same reading one pass back in this block, or from the block before.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import math
from pathlib import Path
import struct
import sys
import time

import numpy as np
import torch as t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'inkling_warp_v14'))
ARMS = ('plain', 'linear', 'fold', 'scrambled', 'local')
LAYERS = tuple(range(6, 24))
CALLS = (*[i for _ in range(3) for i in range(6, 18)], *range(18, 24))
ORDERS = {'a': (1, 2, 3), 'b': (3, 0, 2)}
VALUE = 2
HEAD = struct.Struct('<4sBBBBI')
CURVE = struct.Struct('<ff')
SITE = struct.Struct('<ff')


def combine(arm, c, s, a, b, k):
    if arm == 'plain':
        return a*c
    if arm == 'linear':
        return a*c + b*s
    if arm == 'local':
        s = c
    return a*c + b*s*(k*c).tanh()


def pack(arm, r, g, a, b, curve):
    data = bytearray(HEAD.pack(b'STFL', 1, ARMS.index(arm), 1, 1 << VALUE, sum(1 << i for i in LAYERS)))
    data += CURVE.pack(*curve)
    for x in (r, g):
        data += np.packbits((x >= 0).numpy()).tobytes()
    for pair in zip(a.tolist(), b.tolist(), strict=True):
        data += SITE.pack(*pair)
    return bytes(data) + sha256(data).digest()


def unpack(blob, shape):
    if sha256(blob[:-32]).digest() != blob[-32:]:
        raise ValueError('damaged file')
    magic, version, arm, bits, family, layers = HEAD.unpack_from(blob)
    if (magic, version, bits, family, layers) != (b'STFL', 1, 1, 1 << VALUE, sum(1 << i for i in LAYERS)):
        raise ValueError('format')
    at = HEAD.size
    curve = CURVE.unpack_from(blob, at)
    at += CURVE.size
    signs = []
    for n in shape:
        size = (n + 7)//8
        signs.append(t.from_numpy(np.unpackbits(np.frombuffer(blob, np.uint8, size, at), count=n).astype(np.float32)*2 - 1))
        at += size
    sites = t.tensor(list(SITE.iter_unpack(blob[at:-32])), dtype=t.float32)
    if sites.shape != (len(LAYERS), 2):
        raise ValueError('length')
    return ARMS[arm], *signs, sites[:, 0], sites[:, 1], curve


class Link:
    """Adds the edit to every value product of blocks 6 to 23 and carries readings between calls of one forward pass."""
    def __init__(self, arm, r, g, a, b, curve, mix, seen=None):
        self.arm, self.r, self.g, self.a, self.b, self.curve, self.seen = arm, r, g, a, b, curve, seen
        self.source = g[mix] if arm == 'scrambled' else g
        self.open()

    def open(self):
        self.done, self.last, self.before = [], {}, None

    def add(self, x, i):
        if len(self.done) >= len(CALLS) or CALLS[len(self.done)] != i:
            raise RuntimeError(f'value call {i} out of order after {len(self.done)}')
        k, level = self.curve
        c = x @ self.g
        s = self.last.get(i, self.before)
        s = t.zeros_like(c) if s is None else s
        if s.shape != c.shape:
            raise RuntimeError('readings of different tokens')
        reading = (x @ self.source)*level if self.arm == 'scrambled' else c
        if self.seen is not None:
            self.seen.append((c.detach().clone(), (x @ self.source).detach().clone()))
        self.last[i] = self.before = reading
        self.done.append(i)
        n = i - LAYERS[0]
        return combine(self.arm, c, s, self.a[n], self.b[n], k)[:, None] * self.r


@contextmanager
def linked(attention, link, names):
    if 'read' in vars(attention):
        raise RuntimeError('another edit is on')
    original = attention.read

    def read(x, i, key):
        if i == 0 and key == names[0]:
            if link.done and len(link.done) != len(CALLS):
                raise RuntimeError('a forward pass skipped a value call')
            link.open()
        y = original(x, i, key)
        return y + link.add(x, i) if key == names[VALUE] and i in LAYERS else y
    attention.read = read
    try:
        yield link
        if len(link.done) != len(CALLS):
            raise RuntimeError('the last forward pass skipped a value call')
    finally:
        del attention.read


class Edit:
    def __init__(self, arm, start, mix):
        self.arm, self.mix = arm, mix
        r, g, gain, self.unit = start
        self.r, self.g = (x.clone().requires_grad_() for x in (r, g))
        strength = float(r.norm()*g.norm()) / math.sqrt(r.numel()*g.numel())
        self.a = (gain*strength/self.unit).requires_grad_()
        self.b = t.zeros_like(self.a).requires_grad_()
        self.curve = (1., 1.)
        self.opt = t.optim.Adam([dict(params=[x], lr=.06*float(x.detach().square().mean().sqrt())) for x in (self.r, self.g)]
                                + [dict(params=[self.a, self.b], lr=.12)], eps=1e-9, foreach=False)

    def blob(self):
        a, b = (x.detach()*self.unit for x in (self.a, self.b))
        return pack(self.arm, self.r.detach(), self.g.detach(), a, b, self.curve)

    def link(self, training=False, seen=None):
        """Always the numbers in the file. In training, gradients pass straight through the signs."""
        arm, r, g, a, b, curve = unpack(self.blob(), (self.r.numel(), self.g.numel()))
        if training:
            with t.enable_grad():  # The resident model turns gradients off everywhere else.
                r, g = (q + (x - x.detach())/x.detach().square().mean().sqrt() for q, x in ((r, self.r), (g, self.g)))
                a, b = (q + (x - x.detach())*self.unit for q, x in ((a, self.a), (b, self.b)))
        return Link(arm, r, g, a, b, curve, self.mix, seen)

    def step(self):
        leaves = [self.r, self.g, self.a, self.b]
        if self.arm == 'plain':
            self.b.grad = t.zeros_like(self.b)
        if any(x.grad is None or not bool(t.isfinite(x.grad).all()) for x in leaves):
            raise RuntimeError('gradient')
        norm = float(t.nn.utils.clip_grad_norm_(leaves, 1.))
        self.opt.step()
        self.opt.zero_grad(set_to_none=True)
        with t.no_grad():
            self.a.clamp_(-4, 4)
            self.b.clamp_(-4, 4)
        return norm


def start(packet, weights):
    r, g = (t.frombuffer(bytearray(x), dtype=t.int8).float() for x in packet.factors[VALUE])
    sites = [packet.sites[4*i + VALUE] for i in LAYERS]
    gain = t.tensor([x[0]/(1 << 38) for x in sites], dtype=t.float32)
    unit = t.tensor([.01*float(weights[4*i + VALUE].std()) for i in LAYERS], dtype=t.float32)
    return r, g, gain, unit


def passes(session, edit, batch, training, seen=None):
    """Loss of one batch with the edit on. In training the gradient reaches the edit's own numbers."""
    import backprop as bp
    import target_loss as cost
    from common import NAMES
    from run import model
    model.guard(24)
    tree, y, n = cost.trace(batch)
    m = session.model
    with linked(m.attention, edit.link(training, seen), NAMES):
        with t.set_grad_enabled(training):
            h = bp.features(m, tree)
        value, hits, slope = cost.pass_vjp(h.detach(), m.d['lm_head.weight'], y)
        if training:
            t.autograd.backward(h, slope)
    return float(value), int(hits), n


def main():
    p = argparse.ArgumentParser()
    p.add_argument('out', type=Path)
    p.add_argument('--smoke', action='store_true')
    args = p.parse_args()
    out = args.out.resolve()
    from common import SHAPES, check, emit, runtime, sha
    from live import Resident, attach, rows
    from packet import RANK1, RAW, decode
    from play import stamps
    runtime('lora_function_fold', 'train-prompts.json')
    blob = (HERE.parent / 'inkling_warp_v14/packets/rank1.bin').read_bytes()
    packet = decode(blob)
    check((packet.mode, packet.alignment) == (RANK1, RAW), 'starting packet')
    tok = attach()
    import target_loss as cost
    train, held, dev = (rows(tok, x) for x in ('train', 'validation', 'dev'))
    check((len(train), len(held), len(dev)) == (16, 4, 16), 'requests')
    session = Resident(tok)
    initial = stamps(session.weights)
    begin = start(packet, session.weights)
    mix = t.randperm(SHAPES[VALUE][1], generator=t.Generator().manual_seed(94))
    arms, orders, every = ARMS, ORDERS, 8
    if args.smoke:  # Never touches the 16 scored requests.
        arms, orders, every, dev = ('plain', 'scrambled', 'fold'), {'a': (1,)}, 8, held
    emit(event='inputs', start=sha(blob), arms=arms, orders=orders, unit=begin[3].tolist())
    for tag, epochs in orders.items():
        for arm in arms:
            edit = Edit(arm, begin, mix)
            name = f'{arm}-{tag}'
            seen = []
            first = next(iter(cost.order(train, 1, width=2)))
            before = passes(session, edit, first, False, seen)
            sizes = [float(t.cat(x).square().mean().sqrt()) for x in zip(*seen, strict=True)]
            edit.curve = (1/sizes[0], sizes[0]/sizes[1] if arm == 'scrambled' else 1.)
            emit(event='start', arm=name, loss=before[0], hits=before[1], count=before[2], sizes=sizes, bytes=len(edit.blob()))
            kept, step = [], 0
            for epoch in epochs:
                for batch in cost.order(train, epoch, width=2):
                    step += 1
                    tick = time.perf_counter()
                    value, hits, n = passes(session, edit, batch, True)
                    norm = edit.step()
                    emit(event='update', arm=name, step=step, loss=value, hits=hits, count=n, norm=norm,
                         seconds=time.perf_counter()-tick)
                    if step % every == 0:
                        value, hits, n = passes(session, edit, held, False)
                        kept.append((value, step, edit.blob()))
                        emit(event='validation', arm=name, step=step, loss=value, hits=hits, count=n)
            value, step, best = min(kept)
            (out / (name + '.stfl')).write_bytes(best)
            _, r, g, a, b, curve = unpack(best, SHAPES[VALUE])
            emit(event='selected', arm=name, step=step, loss=value, sha=sha(best), bytes=len(best), a=a.tolist(), b=b.tolist(), curve=curve)
            from common import NAMES
            with linked(session.model.attention, Link(arm, r, g, a, b, curve, mix), NAMES):
                emit(event='active', arm=name, **session.facts())
                session.decode(dev, name, out)
            check(stamps(session.weights) == initial, 'weights moved')
            session.verify(name, full=True)
    emit(event='complete', arms=len(arms)*len(orders), **initial)


if __name__ == '__main__':
    main()
