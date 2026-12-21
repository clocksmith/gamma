"""compact.py's file, with each matrix change measured on the inputs the matrix really sees.

compact.pack keeps the directions of D = B @ A that hold the most of |D|^2, the change in the weights. A matrix's output moves
by D @ x, so what matters is the mean of |(D - E) @ x|^2 over its inputs x, which is |(D - E) @ L|^2 for C = L @ L.T, the
inputs' mean second moment. Here the cut is the SVD of D @ L = B @ (A @ L), mapped back by L^-1, the strongest directions
are chosen by that measure across all matrices, and each direction's gain is fitted in it too. The file is compact.py's STLR
format, so compact.unpack, compact.apply and the exact undo are unchanged.

pack(pairs, moments, limit, bits) -> (file, share left out on the inputs, share left out in the weights)
pairs: {(block, site): (A, B)}; moments: {(block, site): C}, the mean of x x^T over recorded inputs to that matrix.
"""
from hashlib import sha256
import struct

import torch

import compact

FLOOR = 1e-6  # added to C's diagonal, relative to its mean, so L is never singular


def root(c):
    """L with L @ L.T = C plus a floor, in float64."""
    c = c.double()
    c = (c + c.T) / 2
    return torch.linalg.cholesky(c + FLOOR * float(c.diagonal().mean()) * torch.eye(len(c), dtype=torch.float64))


def directions(a, b, low):
    """D @ L = u * s @ w, strongest first, and v = w @ L^-1, so D = u * s @ v."""
    u, s, w = compact.directions(a.double() @ low, b)
    return u, s, w, torch.linalg.solve_triangular(low.T, w.T, upper=True).T


def codes(v, low, bits):
    """compact.codes for an input vector, with the step chosen by how much of v @ L the code holds on the inputs."""
    if bits == 1:
        return compact.codes(v, bits)
    top, best, seen = (1 << bits - 1) - 1, None, v @ low
    for part in torch.linspace(.3, 1, 29, dtype=torch.float64):
        step = v.abs().max() * part / top
        if step == 0:
            return torch.zeros_like(v, dtype=torch.int8)
        q = (v / step).round().clamp(-top, top)
        held = q @ low
        fit = (held @ seen) ** 2 / (held @ held)
        if best is None or fit > best[0]:
            best = fit, q
    return best[1].to(torch.int8)


def pack(pairs, moments, limit, bits):
    roots = {k: root(moments[k]) for k in pairs}
    parts = {k: directions(*pairs[k], roots[k]) for k in pairs}
    shapes = {k: (b.shape[0], a.shape[1]) for k, (a, b) in pairs.items()}
    kept = compact.choose({k: p[1] for k, p in parts.items()}, shapes, limit, bits)
    total = sum(float((p[1] ** 2).sum()) for p in parts.values())
    plain = sum(float(((b.double() @ a.double()) ** 2).sum()) for a, b in pairs.values())
    missed = sum(float((p[1] ** 2).sum()) for k, p in parts.items() if k not in kept)
    plain_missed = sum(float(((b.double() @ a.double()) ** 2).sum()) for k, (a, b) in pairs.items() if k not in kept)
    data = bytearray(compact.HEAD.pack(b'STLR', 1, bits, len(kept)))
    for (block, site), n in sorted(kept.items(), key=lambda x: (x[0][0], compact.SITES.index(x[0][1]))):
        u, s, w, v = parts[block, site]
        low = roots[block, site]
        left = torch.stack([compact.codes(u[:, i], bits) for i in range(n)])
        right = torch.stack([codes(v[i], low, bits) for i in range(n)])
        x, z = left.double(), right.double() @ low  # an input code seen on the inputs: y @ L
        # Gains that fit D @ L best, given the codes: the normal equations of |D L - sum g_i x_i (y_i L)|^2.
        normal, target = (x @ x.T) * (z @ z.T), ((x @ u) * (z @ w.T) * s).sum(1)
        gain = torch.linalg.lstsq(normal, target[:, None]).solution[:, 0].float()
        g = gain.double()
        missed += float((s ** 2).sum() - 2 * g @ target + g @ normal @ g)
        a, b = pairs[block, site]
        plain_missed += float(((b.double() @ a.double() - (x.T * g) @ right.double()) ** 2).sum())
        data += compact.ITEM.pack(block, compact.SITES.index(site), n, *shapes[block, site])
        for i in range(n):
            data += struct.pack('<f', gain[i]) + compact.squeeze(left[i], bits) + compact.squeeze(right[i], bits)
    return bytes(data) + sha256(data).digest(), missed / total, plain_missed / plain


def left_out(pairs, moments, edit):
    """The share of the change a file leaves out, on the inputs and in the weights, from the file alone."""
    on = off = whole_on = whole_off = 0.
    for k, (a, b) in pairs.items():
        d = b.double() @ a.double()
        if k in edit:
            gain, left, right = edit[k]
            e = (left.double().T * gain.double()) @ right.double()
        else:
            e = torch.zeros_like(d)
        c = moments[k].double()
        on += float(((d - e) @ c * (d - e)).sum())
        whole_on += float((d @ c * d).sum())
        off += float(((d - e) ** 2).sum())
        whole_off += float((d ** 2).sum())
    return on / whole_on, off / whole_off
