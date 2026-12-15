"""One family of real activations. A new projection matrix at each layer, shared learned vectors."""
import math
from pathlib import Path

import numpy as np
import torch as t

from common import NAMES, SHAPES, base, check, raw, read_tensor, sha
from packet import ANCHORS, ANCHOR, RESIDUAL, RAW, Q2, RANK1, REAL, VERA, WAVE, order, unpack_codes

ARMS = ('q2', 'rank1', 'vera', 'real', 'wave', 'columns', 'fixed', 'canonical',
        'structured', 'entries', 'gaussian')
DIAGNOSTICS = ('structured', 'entries', 'gaussian')
MODE = dict(rank1=RANK1, q2=Q2, real=REAL, vera=VERA)
AXIS = dict(canonical=ANCHOR, columns=RESIDUAL)
SEED = 1407


def vera_matrices(s):
    m,n = SHAPES[s%4]
    gen = t.Generator().manual_seed(141000+s)
    return t.randn(m, n, generator=gen)/math.sqrt(n), t.randn(n, n, generator=gen)


def exact_codes(packet, i, w):
    r,g = packet.factors[i%4]
    a = lambda q: unpack_codes(q) if packet.mode == Q2 else t.frombuffer(bytearray(q), dtype=t.int8).float()
    x,y = a(r), a(g)
    if packet.alignment == ANCHOR:
        x = x[order(w)]
    return x, y, packet.sites[i][0] / 2**38


def apply_vera(x, r, g, scale, mats):
    b,a = mats
    return (((x @ a.T)*g) @ b.T)*r*scale


def read_pairs(folder, hashes, split, i):
    path = folder / f'{split}-{i}.pt'
    check(sha(path.read_bytes()) == hashes[split, i], 'unverified capture')
    x, y = t.load(path, map_location='cpu', weights_only=True)
    m,n = SHAPES[i%4]
    count = (96 if split == 'train' else 24) * (3 if 6 <= i//4 < 18 else 1)
    check(x.shape == (count,n) and y.shape == (count,m), 'capture shape')
    return x, y


class Target:
    def __init__(self, i, folder, digests):
        self.i = i
        self.x, self.y = read_pairs(folder, digests, 'train', i)
        self.v, self.z = read_pairs(folder, digests, 'validation', i)
        self.w = read_tensor(f'model.layers.{i//4}.{NAMES[i%4]}')
        self.m, self.n = self.w.shape
        self.sigma = float(self.w.std())
        self.shift, self.period = base.pick_lut_shift_q23(self.sigma)
        self.unit = float(self.y.norm()/self.x.norm())/math.sqrt(self.m)
        self.omega = 2*math.pi/self.period
        self.perm = order(self.w)
        self.extra = None

    def prepare(self, arm):
        self.extra = self.even = self.first = self.inv = None
        if arm == 'vera':
            self.extra = vera_matrices(self.i)
            return
        if arm in ('rank1', 'q2'):
            return
        gen = t.Generator().manual_seed(71840+self.i)
        w = self.w
        if arm == 'gaussian':
            noise = t.randn(w.shape, generator=gen)
            w = (noise-noise.mean())*(self.sigma/noise.std()) + self.w.mean()
        u,v = w[:, ::2].contiguous(), w[:, 1::2].contiguous()
        if arm in ('structured','entries'):
            if arm == 'structured':
                rp = t.randperm(len(u), generator=gen)
                cp = t.randperm(u.shape[1], generator=gen)
                p = (rp[:, None]*u.shape[1] + cp).reshape(-1)
            else:
                p = t.randperm(u.numel(), generator=gen)
            v = v.reshape(-1)[p].view_as(v)
            self.inv = t.empty_like(p)
            self.inv[p] = t.arange(p.numel())
        self.even, self.first = u, self.phi(v, arm)

    def phi(self, v, arm):
        return (v / self.sigma).clamp(-4, 4) if arm == 'real' else (self.omega*v).sin()

    def delta(self, r, g, amp, arm, indexed=False):
        if arm == 'canonical' and not indexed:
            r = r[self.perm]
        da = (amp*r[:, None])*g[None, ::2]*self.first
        partner = self.even + da
        if self.inv is not None:
            partner = partner.reshape(-1)[self.inv].view_as(da)
        db = (amp*r[:, None])*g[None, 1::2]*self.phi(partner, arm)
        return da, db

    def response(self, x, r, g, gain, arm):
        if arm == 'q2':
            return ((x @ g.T) @ r) * gain
        if arm == 'rank1':
            return (x @ g)[:, None] * r * gain
        if arm == 'vera':
            return apply_vera(x, r, g, gain, self.extra)
        da, db = self.delta(r, g, gain, arm)
        return x[:, ::2] @ da.T + x[:, 1::2] @ db.T

    def code_error(self, packet):
        """Quantized coefficients + Q38 amplitude, continuous partner and no final grid rounding."""
        r,g,s = exact_codes(packet, self.i, self.w)
        if packet.mode in (WAVE, REAL):
            da, db = self.delta(r, g, s, 'real' if packet.mode == REAL else 'wave', True)
            response = self.v[:, ::2] @ da.T + self.v[:, 1::2] @ db.T
        else:
            response = self.response(self.v, r, g, s, {RANK1:'rank1', Q2:'q2', VERA:'vera'}[packet.mode])
        return float((response-self.z).square().sum()/self.z.square().sum())


def initial(family, arm):
    m,n = SHAPES[family]
    gen = t.Generator().manual_seed(SEED+family)
    def rand(d):
        return t.randn((4,d) if arm == 'q2' else (d,), generator=gen) * .35
    r,g = rand(m),rand(n)
    if arm == 'columns':
        r.fill_(1.)
    if arm in ('canonical', 'fixed'):
        g[:ANCHORS] = 0
    return r,g


def params(r, g, arm):
    quant = base.quant_i2_ste if arm == 'q2' else base.quant_i8_ste
    return quant(r),quant(g)
