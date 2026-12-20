"""Reversible functions of the stored weights. One column of a pair moves by an amount computed from the other.

Each matrix family shares a row vector r and a column vector g across layers. Each matrix has one gain.
    even += gain * r[row] * g[even] * f(odd / sigma)
    odd  += gain * r[row] * g[odd]  * f(new even / sigma)
Weights move in whole steps of 2**-23, so subtracting the same steps restores them exactly.
"""
import math

import torch as t

GRID = 1 << 23
# name: (function of z, k, c), start k, start c, k can move, c can move
FUNCTIONS = {
    'constant': (lambda z, k, c: t.ones_like(z), 0., 0., False, False),
    'sine': (lambda z, k, c: (k*z).sin(), 1.5, 0., True, False),
    'sine_phase': (lambda z, k, c: (k*z + c).sin(), 1.5, math.pi/4, True, True),
    'cosine': (lambda z, k, c: (k*z).cos(), 1.5, 0., True, False),
    'tanh_offset': (lambda z, k, c: (k*z + c).tanh(), 1.5, 1., True, True),
    'arctan_offset': (lambda z, k, c: (k*z + c).atan(), 1.5, 1., True, True),
    'sine_of_tanh': (lambda z, k, c: (2*(k*z).tanh() + c).sin(), 1.5, math.pi/4, True, True),
    # The same shapes held at their starting curvature, so they cannot flatten into a constant.
    'sine_phase_held': (lambda z, k, c: (k*z + c).sin(), 1.5, math.pi/4, False, False),
    'cosine_held': (lambda z, k, c: (k*z).cos(), 1.5, 0., False, False),
    'tanh_offset_held': (lambda z, k, c: (k*z + c).tanh(), 1.5, 1., False, False),
}


class Straight(t.autograd.Function):
    """Round to the stored code going forward, pass the gradient straight through."""
    @staticmethod
    def forward(ctx, x, bits):
        return quantize(x, bits)

    @staticmethod
    def backward(ctx, g):
        return g, None


def quantize(x, bits):
    if bits == 1:
        return t.where(x >= 0, 1., -1.) * x.abs().mean()
    scale = x.abs().max().clamp_min(1e-8) / 127
    return (x / scale).round().clamp(-127, 127) * scale


def size(sites, rows, columns, bits):
    """Stored bytes: codes, one gain and one sigma per matrix, scale, k and c per family, checksum."""
    return sum((m*bits + 7)//8 + (n*bits + 7)//8 + 12 for m, n in zip(rows, columns, strict=True)) + 12*sites + 40


def response(x, u, v, f, r, g, gain):
    """Output change for inputs x, to first order in the size of the edit. u and v are the even and odd columns over sigma."""
    return ((x[:, ::2]*g[::2]) @ f(v).T + (x[:, 1::2]*g[1::2]) @ f(u).T) * r * gain


def steps(amount, f, other, sigma):
    return (amount * f(other.double() / (GRID*sigma))).round()


@t.no_grad()
def apply(w, f, r, g, gain, sigma, sign, rows=256):
    """Change w in place. Returns moved and skipped pairs. Nothing is written if any value leaves the range."""
    parts = []
    moved = skipped = 0
    for lo in range(0, len(w), rows):
        q = w[lo:lo+rows].double() * GRID
        a, b = q[:, ::2].clone(), q[:, 1::2].clone()
        on = (a == a.round()) & (b == b.round()) & (a.abs() < 2*GRID) & (b.abs() < 2*GRID)
        scale = r[lo:lo+rows, None].double() * gain * GRID
        left, right = scale*g[None, ::2].double(), scale*g[None, 1::2].double()
        if sign > 0:
            a = t.where(on, a + steps(left, f, b, sigma), a)
            b = t.where(on, b + steps(right, f, a, sigma), b)
        else:
            b = t.where(on, b - steps(right, f, a, sigma), b)
            a = t.where(on, a - steps(left, f, b, sigma), a)
        if bool((a[on].abs() >= 2*GRID).any() or (b[on].abs() >= 2*GRID).any()):
            raise OverflowError('a weight would leave the exact range')
        parts.append((a, b))
        moved += int(on.sum())
        skipped += int((~on).sum())
    for k, (a, b) in enumerate(parts):
        block = w[k*rows:(k+1)*rows]
        block[:, ::2] = (a / GRID).float()
        block[:, 1::2] = (b / GRID).float()
    return moved, skipped


def self_test():
    gen = t.Generator().manual_seed(5)
    w = (t.randn(600, 64, generator=gen) * .02).bfloat16().float()
    w[3, 4] = 2.**-30  # off the grid, so its pair must be skipped
    r, g = quantize(t.randn(600, generator=gen), 8), quantize(t.randn(64, generator=gen), 8)
    x = t.randn(9, 64, generator=gen)
    sigma = float(w.std())
    for name, (shape, k, c, *_) in FUNCTIONS.items():
        def f(z, shape=shape, k=k, c=c):
            return shape(z, k, c)
        first = w.clone()
        moved, skipped = apply(first, f, r, g, 2e-4, sigma, 1)
        assert moved + skipped == 600*32 and skipped >= 1
        # A skipped pair does not move, so compare the response with those pairs left out.
        want = response(x, w[:, ::2]/sigma, w[:, 1::2]/sigma, f, r, g, 2e-4)
        q = w.double() * GRID
        off = (q[:, ::2] != q[:, ::2].round()) | (q[:, 1::2] != q[:, 1::2].round())
        assert int(off.sum()) == skipped
        missed = t.zeros_like(w)
        missed[:, ::2] = t.where(off, 2e-4*r[:, None]*g[::2]*f(w[:, 1::2]/sigma), 0.)
        missed[:, 1::2] = t.where(off, 2e-4*r[:, None]*g[1::2]*f(w[:, ::2]/sigma), 0.)
        got = x @ (first - w + missed).T
        error = float((got - want).norm() / want.norm())
        assert error < .03, (name, error)  # The second column sees the moved first column. response() ignores that.
        second = first.clone()
        apply(second, f, g[:1].repeat(600), g, 1e-4, sigma, 1)
        apply(second, f, g[:1].repeat(600), g, 1e-4, sigma, -1)
        assert t.equal(second, first)
        apply(first, f, r, g, 2e-4, sigma, -1)
        assert t.equal(first, w), name
    try:
        apply(w.clone(), lambda z: t.ones_like(z), r, g, 10., sigma, 1)
    except OverflowError:
        pass
    else:
        raise AssertionError('overflow accepted')
    print('functions ok')


if __name__ == '__main__':
    self_test()
