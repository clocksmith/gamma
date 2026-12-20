"""Train an ordinary LoRA on WGSL repairs answered without a thought. One resident Inkling, CPU, full weight gradients."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
import time

import torch as t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(os.environ.get('ST14', HERE.parents[1] / 'inkling_warp_v14'))))
from common import NAMES, SHAPES, check, emit, runtime, sha
from live import Resident, attach
from play import stamps

LEVEL = '0.2'
HELD = 10  # helpers kept out of training
ASK = ('This WGSL code is broken. It may fail to compile, give wrong results, or both. Task: {spec}\n\n```wgsl\n{code}\n```\n\n'
       'Reply with the complete corrected WGSL in one code block. Keep the function name, parameter types and return type.')


def examples(tok, path):
    """The exact prompt of the direct arm, then the correct helper. Broken versions of one helper stay on one side."""
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    end, text = '<|end_message|>', '<|content_text|>'
    items = []
    for r in rows:
        before = ('<|message_system|>' + text + 'Thinking effort level: ' + LEVEL + end + '<|message_user|>' + text
                  + ASK.format(**r) + end + '<|message_model|>' + text)
        ids, goal = (tok.encode(s, add_special_tokens=False).ids
                     for s in (before, '```wgsl\n' + r['answer'] + '\n```' + end))
        check(len(ids) + len(goal) <= 512, 'length ' + r['case'])
        items.append(dict(case=r['case'], helper=r['case'].rsplit('-', 1)[0], ids=ids, goal=goal))
    helpers = sorted({x['helper'] for x in items}, key=lambda h: sha256(('wgsl/held/' + h).encode()).digest())
    held = set(helpers[:HELD])
    return [x for x in items if x['helper'] not in held], [x for x in items if x['helper'] in held]


class Lora:
    """B @ A on every query, key and value matrix. A starts random and B at zero, so the model starts unchanged."""
    def __init__(self, weights, rank, scale, seed):
        gen = t.Generator().manual_seed(seed)
        self.sites = [i for i in range(96) if i % 4 != 3]
        self.weights, self.rank, self.scale = weights, rank, scale
        self.stock = {i: weights[i].clone() for i in self.sites}
        self.a = {i: t.randn(rank, SHAPES[i % 4][1], generator=gen) / math.sqrt(SHAPES[i % 4][1]) for i in self.sites}
        self.b = {i: t.zeros(SHAPES[i % 4][0], rank) for i in self.sites}

    def on(self):
        for i in self.sites:
            t.add(self.stock[i], self.b[i] @ self.a[i], alpha=self.scale, out=self.weights[i])

    def off(self):
        for i in self.sites:
            self.weights[i].copy_(self.stock[i])

    def contract(self, grads):
        for i, g in zip(self.sites, grads, strict=True):
            self.a[i].grad = self.scale * (self.b[i].T @ g)
            self.b[i].grad = self.scale * (g @ self.a[i].T)

    def save(self, path):
        t.save(dict(rank=self.rank, scale=self.scale, names=NAMES[:3],
                    a={i: v.detach().clone() for i, v in self.a.items()},
                    b={i: v.detach().clone() for i, v in self.b.items()}), path)
        return sha(path.read_bytes())


def loss_on(session, batch, sites=None):
    import backprop as bp
    import target_loss as cost
    from run import model
    model.guard(16)
    tree, y, n = cost.trace(batch)
    m = session.model
    if sites is None:
        h = bp.features(m, tree)
        value, hits, _ = cost.pass_vjp(h, m.d['lm_head.weight'], y)
        return float(value), int(hits), n
    for w in sites:
        w.requires_grad_(True)
    try:
        with t.enable_grad():
            h = bp.features(m, tree)
        value, hits, slope = cost.pass_vjp(h, m.d['lm_head.weight'], y)
        return float(value), int(hits), n, t.autograd.grad(h, sites, grad_outputs=slope)
    finally:
        for w in sites:
            w.requires_grad_(False)


def validate(session, held, step):
    import target_loss as cost
    total = hits = count = 0
    for batch in cost.order(held, 0, 2):
        value, right, n = loss_on(session, batch)
        total, hits, count = total + value*n, hits + right, count + n
    emit(event='validation', step=step, loss=total/count, hits=hits, count=count)
    return total / count


def main():
    p = argparse.ArgumentParser()
    p.add_argument('pairs', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--rank', type=int, default=8)
    p.add_argument('--scale', type=float, default=1.)
    p.add_argument('--rate', type=float, default=1e-3)
    p.add_argument('--epochs', type=int, default=1)
    p.add_argument('--every', type=int, default=33)
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    pairs, out = a.pairs.resolve(), a.out.resolve()
    runtime('wgsl_lora', pairs.name)
    tok = attach()
    train, held = examples(tok, pairs)
    emit(event='inputs', pairs=sha(pairs.read_bytes()), train=len(train), held=len(held),
         held_helpers=sorted({x['helper'] for x in held}), longest=max(len(x['ids']) + len(x['goal']) for x in train + held),
         rank=a.rank, scale=a.scale, rate=a.rate, epochs=a.epochs)
    if a.check:
        return
    import target_loss as cost
    session = Resident(tok)
    initial = stamps(session.weights)
    lora = Lora(session.weights, a.rank, a.scale, 2026)
    leaves = [v for side in (lora.a, lora.b) for v in side.values()]
    opt = t.optim.Adam(leaves, lr=a.rate, foreach=False)
    sites = [session.weights[i] for i in lora.sites]
    best = (validate(session, held, 0), 0)
    total = a.epochs * math.ceil(len(train) / 2)
    step = 0
    for epoch in range(1, a.epochs + 1):
        for batch in cost.order(train, epoch, 2):
            step += 1
            start = time.perf_counter()
            for group in opt.param_groups:
                group['lr'] = a.rate * min(step/10, 1) * .5*(1 + math.cos(math.pi*step/(total + 1)))
            value, hits, n, grads = loss_on(session, batch, sites)
            lora.contract(grads)
            del grads
            norm = float(t.nn.utils.clip_grad_norm_(leaves, 1., error_if_nonfinite=True))
            opt.step()
            opt.zero_grad(set_to_none=True)
            lora.on()
            emit(event='update', step=step, of=total, loss=value, hits=hits, count=n, norm=norm,
                 seconds=time.perf_counter()-start)
            if step % a.every == 0 or step == total:
                value = validate(session, held, step)
                digest = lora.save(out / f'step-{step}.pt')
                emit(event='saved', step=step, loss=value, adapter=digest, **session.facts())
                best = min(best, (value, step))
    lora.off()
    check(stamps(session.weights) == initial, 'restore')
    session.verify('wgsl_lora', full=True)
    emit(event='complete', steps=step, best_step=best[1], best_loss=best[0])


if __name__ == '__main__':
    main()
