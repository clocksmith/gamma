"""Use the saved additive coefficients externally during full Inkling generation."""
from contextlib import contextmanager
from pathlib import Path
import sys
import textwrap
from time import perf_counter_ns as clock

import torch as t
from mask import source, decode, runtime, check, emit, sha, attach, rows, Resident, stamps
from common import NAMES
from live import groups, read


def coefficients(blob, neutral):
    p = decode(blob)
    result = []
    for a, b in p.factors:
        y, x = [t.frombuffer(bytearray(f), dtype=t.int8).float() for f in (a, b)]
        if neutral:
            y.zero_()
        result.append((x, y))
    return result, [s[0] / (1 << 38) for s in p.sites]


def router(api):
    # Only the hash-checked packed v10 implementation gets compiled.
    body = api.src[api.src.index('    def moe('):api.src.index('    def block(')]
    needle = 't.sigmoid(x @ w["mlp.gate.weight"].T)'
    check(body.count(needle) == 1, 'router graph')
    body = body.replace(needle, 't.sigmoid(self.st15(x, x @ w["mlp.gate.weight"].T, i, 3))')
    table = {}
    exec(compile(textwrap.dedent(body), 'pinned-st15-router', 'exec'), vars(api), table)
    return table['moe']


class Sidecar:
    def __init__(self, resident):
        self.session = resident
        self.router = router(resident.serve.api)
        self.retarget = {}
        for kind in ('normal', 'faster'):
            parent = getattr(resident.serve, kind)
            self.retarget[kind] = type('Corrected'+kind, (parent,), dict(moe=self.router))

    def reset(self):
        self.calls = [[0]*4 for _ in range(2)]
        self.ns = [[0]*4 for _ in range(2)]
        self.rows = [[0]*4 for _ in range(2)]

    def apply(self, x, out, i, f):
        tick = clock()
        col, row = self.vec[f]
        out.addr_(t.mv(x, col), row, alpha=self.scale[4*i+f])
        b = int(x.shape[0] <= 8)
        self.calls[b][f] += 1
        self.rows[b][f] += x.shape[0]
        self.ns[b][f] += clock() - tick
        return out

    @contextmanager
    def live(self, blob, neutral):
        tick = clock()
        self.vec, self.scale = coefficients(blob, neutral)
        model, serve = self.session.model, self.session.serve
        att = model.attention
        check('read' not in vars(att) and not hasattr(model, 'st15'), 'already active')
        saved = {k:getattr(serve,k) for k in self.retarget}
        lookup = {k:i for i,k in enumerate(NAMES[:3])}
        base = att.read
        self.reset()
        def correct(x, i, key):
            y = base(x, i, key)
            return self.apply(x, y, i, lookup[key]) if key in lookup else y
        costs = dict(factor_bytes=sum(tensor.nbytes for pair in self.vec for tensor in pair),
                     scalar_count=len(self.scale))
        try:
            for k, cls in self.retarget.items():
                setattr(serve, k, cls)
            model.st15 = self.apply
            att.read = correct
            costs['open_ns'] = clock() - tick
            yield costs
        finally:
            tick = clock()
            for k, cls in saved.items():
                setattr(serve, k, cls)
            if 'read' in vars(att):
                del att.read
            if hasattr(model, 'st15'):
                del model.st15
            del self.vec, self.scale
            costs['close_ns'] = clock() - tick


def test_math(tok, items, blob):
    from run import model
    router(model)
    coeff, scales = coefficients(blob, False)
    gen = t.Generator().manual_seed(109)
    for idx, gain in enumerate(scales):
        c, r = coeff[idx % 4]
        x = t.randn(2, len(c), generator=gen)
        u = t.zeros(2, len(r)).addr_(t.mv(x,c), r, alpha=gain)
        expected = (x.double() @ c.double())[:,None] * r.double() * gain
        check(t.allclose(u.double(), expected, atol=2e-5, rtol=1.e-4), 'rank one arithmetic')
    emit(event='preflight', gains=len(scales), groups=[len(batch) for batch in groups(items)],
         packet=sha(blob))


def main(out):
    runtime('st15_cpu', 'dev-prompts.json')
    tok = attach()
    items = rows(tok, 'dev')
    blob = source()
    test_math(tok, items, blob)
    if '--check' in sys.argv:
        return
    resident = Resident(tok)
    initial = stamps(resident.weights)
    side = Sidecar(resident)
    for arm in ('external1', 'neutral', 'base', 'external2'):
        if arm == 'base':
            then = clock()
            resident.decode(items, arm, out)
            emit(event='clock', arm=arm, total_ns=clock()-then)
        else:
            with side.live(blob, arm=='neutral') as costs:
                emit(event='active', arm=arm, **resident.facts())
                side.reset()
                then = clock()
                resident.decode(items, arm, out)
                total = clock()-then
            pred = read(out / (arm+'.predictions'))
            batches = list(groups(items))
            steps = sum(max(pred[k]['tokens'] for k in b)-1 for b in batches)
            check(side.calls == [[len(batches)*48]*4, [steps*48]*4], 'missing projection')
            check(sum(sum(s) for s in side.ns) <= total, 'clock overlap')
            emit(event='clock', arm=arm, total_ns=total, steps=steps, calls=side.calls,
                 rows=side.rows, correction_ns=side.ns, **costs)
        check(stamps(resident.weights) == initial, 'site restoration')
        resident.verify(arm, full=True)
    for a,b in [('base','neutral'),('external1','external2')]:
        check((out/(a+'.predictions')).read_bytes() == (out/(b+'.predictions')).read_bytes(), 'repeat')
    emit(event='complete', count=4)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
