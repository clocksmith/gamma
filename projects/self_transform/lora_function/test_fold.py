"""The link on a small stand-in: call order, gradients, causality, size, undo."""
import torch as t

import fold

NAMES = ('q', 'k', 'v')
M, N = 576, 1152
t.set_grad_enabled(False)  # As in the resident model.
gen = t.Generator().manual_seed(3)
W = {(i, k): t.randn(M, N, generator=gen)*.02 for i in range(24) for k in NAMES}


class Attention:
    def read(self, x, i, key):
        return x @ W[i, key].T


def forward(at, x):
    out = []
    for i in (*range(6), *fold.CALLS):
        for key in NAMES:
            y = at.read(x, i, key)
        x = t.nn.functional.normalize(x + t.cat([y, y], 1).sin(), dim=1)*N**.5
        out.append(y)
    return x, out


x = t.randn(5, N, generator=gen)
mix = t.randperm(N, generator=gen)
begin = (t.randn(M, generator=gen), t.randn(N, generator=gen), t.full((18,), 2e-5), t.full((18,), 2e-4))
at = Attention()
stock, _ = forward(at, x)
start = {}
for arm in fold.ARMS:
    edit = fold.Edit(arm, begin, mix)
    edit.curve = (.03, 1.)
    blob = edit.blob()
    # The 612 bytes are for the real 2304 by 2304-wide sizes; here only the parts must add up.
    assert len(blob) == 12 + 8 + M//8 + N//8 + 18*8 + 32
    with fold.linked(at, edit.link(), NAMES):
        start[arm], _ = forward(at, x)
    assert t.equal(forward(at, x)[0], stock), 'undo'
    edit.b.data.fill_(.5)
    with fold.linked(at, edit.link(), NAMES):
        whole, _ = forward(at, x)
        one = t.cat([forward(at, x[j:j+1])[0] for j in range(5)])
    assert t.allclose(whole, one, atol=1e-3), 'one token changed another'
    assert (arm == 'plain') == t.equal(whole, start[arm]), arm
    target = t.randn(whole.shape, generator=t.Generator().manual_seed(4))

    def loss(link, training=False):
        with fold.linked(at, link, NAMES), t.set_grad_enabled(training):
            return (forward(at, x)[0]*target).sum()
    loss(edit.link(True), True).backward()
    for side in ('a', 'b')[:1 if arm == 'plain' else 2]:
        p = getattr(edit, side)
        d, old = t.randn(18, generator=t.Generator().manual_seed(6)), p.detach().clone()
        ends = []
        for sign in (1, -1):
            p.data = old + sign*.02*d
            ends.append(float(loss(edit.link())))
        p.data = old
        slope, want = (ends[0] - ends[1])/.04, float(p.grad @ d)
        assert abs(slope - want) < .03*abs(want) + .05, (arm, side, slope, want)
    edit.step()
assert all(t.equal(start[a], start['plain']) for a in fold.ARMS), 'arms do not start identical'
link = fold.Edit('fold', begin, mix).link()
try:
    with fold.linked(at, link, NAMES):
        at.read(x, 0, 'q')
        at.read(x, 7, 'v')
except RuntimeError:
    pass
else:
    raise AssertionError('wrong order accepted')
assert 'read' not in vars(at)
damaged = bytearray(blob)
damaged[30] ^= 1
try:
    fold.unpack(bytes(damaged), (M, N))
except ValueError:
    pass
else:
    raise AssertionError('damage accepted')
print('fold ok')
