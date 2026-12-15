"""Fixed-order 96-site packets. No lookup tables, saved operands or per-layer factors in the file."""
from contextlib import contextmanager
import ctypes as c
from dataclasses import dataclass
import hashlib
import struct
from threading import RLock
from time import perf_counter

import numpy as np
import torch as t
from common import SHAPES, check, sha

PREFIX = struct.Struct('<4sBBBB')
SITE = struct.Struct('<qBIH')  # scalar Q38, table shift, sigma Q23, stride
SIZE = PREFIX.size + sum(m+n for m, n in SHAPES) + 96*SITE.size + 32
assert SIZE == 15944
WAVE, REAL, RANK1, Q2, VERA = range(1, 6)
RAW, ANCHOR, RESIDUAL = range(3)
LOCK = RLock()
ANCHORS = 32


def order(w):
    # These columns are never changed by an anchored edit. Stable, tie by index.
    # An earlier edit below this one in the stack is allowed to change them.
    energy = w[:, :ANCHORS].double().square().sum(dim=1)
    return t.argsort(t.argsort(energy, stable=True))


def compress(x, two=False):
    x = x.detach().float()
    scale = float(x.abs().max().clamp_min(1e-8)) / (3 if two else 127)
    if two:
        check(x.ndim == 2 and x.shape[0] == 4, 'four components')
        code = ((x/scale).unsqueeze(-1) - t.tensor([-3., -1., 1., 3.])).abs().argmin(-1)
        vals = sum(code[k] << (2*k) for k in range(4)).byte().view(t.int8)
    else:
        check(x.ndim == 1, 'vector')
        vals = (x / scale).round().clamp(-127, 127).to(t.int8)
    return vals.numpy().tobytes(), scale


def unpack_codes(x):
    q = t.frombuffer(bytearray(x), dtype=t.uint8).long()
    return t.stack([((q >> (2*k)) & 3) * 2 - 3 for k in range(4)]).float()


def encode(mode, alignment, factors, meta):
    """meta holds (float gain, shift, sigma code, stride) per site, in layer-major order."""
    check(len(factors) == 4 and len(meta) == 96, 'count')
    data = bytearray(PREFIX.pack(b'ST14', 1, mode, alignment, 0))
    scales = []
    for (r, g), (m, n) in zip(factors, SHAPES, strict=True):
        rb, sr = compress(r, mode == Q2)
        gb, sg = compress(g, mode == Q2)
        check((len(rb), len(gb)) == (m, n), 'shape')
        data.extend(rb + gb)
        scales.append(sr*sg)
    for i, (gain, shift, norm, stride) in enumerate(meta):
        data.extend(SITE.pack(round(gain*scales[i%4]*(1 << 38)), shift, norm, stride))
    data.extend(hashlib.sha256(data).digest())
    blob = bytes(data)
    decode(blob)
    return blob


@dataclass(frozen=True)
class Packet:
    mode: int
    alignment: int
    factors: tuple
    sites: tuple


def decode(blob):
    check(isinstance(blob, bytes) and len(blob) == SIZE, 'size')
    check(hashlib.sha256(blob[:-32]).digest() == blob[-32:], 'integrity')
    magic, version, mode, alignment, flags = PREFIX.unpack_from(blob)
    check(magic == b'ST14' and version == 1 and flags == 0 and mode in range(1,6), 'format')
    check(alignment in (RAW, ANCHOR, RESIDUAL) and (alignment == RAW or mode == WAVE), 'axis')
    factors, pos = [], PREFIX.size
    for m, n in SHAPES:
        r, g = blob[pos:pos+m], blob[pos+m:pos+m+n]
        check(alignment != ANCHOR or not any(g[:ANCHORS]), 'anchor modified')
        check(alignment != RESIDUAL or len(set(r)) == 1, 'private axis')
        factors.append((r, g))
        pos += m+n
    sites = tuple(SITE.iter_unpack(blob[pos:-32]))
    check(len(sites) == 96, 'site count')
    for scale, shift, sigma, stride in sites:
        check(abs(scale) <= 8589934590 and 2 <= shift <= 13 and sigma > 0 and
              1 <= stride <= 1152 and 2304 % (2*stride) == 0, 'site range')
        check(mode not in (Q2, VERA) or stride == 1, 'additive stride')
    return Packet(mode, alignment, tuple(factors), sites)


class Site(c.Structure):
    _fields_ = ([(k, c.c_void_p) for k in ('w', 'r', 'g')] + [('scale', c.c_int64)] +
                [(k, c.c_int32) for k in ('m', 'n', 'mode', 'shift', 'sigma', 'stride')])


class Refusal(ValueError):
    pass


class Engine:
    """Exclusive writer. The caller must quiesce inference before switching."""
    def __init__(self, library, weights, threads=6):
        check(len(weights) == 96 and 1 <= threads <= 16, 'bundle dimensions')
        self.weights, self.threads, self.poisoned = tuple(weights), threads, False
        for i, w in enumerate(weights):
            check(w.device.type == 'cpu' and w.dtype == t.float32 and w.is_contiguous() and
                  tuple(w.shape) == SHAPES[i%4] and not w.requires_grad, 'resident site')
        ranges = sorted((x.data_ptr(), x.data_ptr()+x.nbytes) for x in weights)
        check(all(a[1] <= b[0] for a,b in zip(ranges, ranges[1:])), 'alias')
        f = c.CDLL(str(library)).st14_apply
        f.argtypes = [c.POINTER(Site), c.c_int, c.c_int, c.c_int,
                      c.POINTER(c.c_int64), c.POINTER(c.c_int64), c.POINTER(c.c_int)]
        f.restype = c.c_int
        self.call = f

    def apply(self, blob, sign):
        with LOCK:
            check(not self.poisoned and sign in (-1, 1), 'writer state')
            start = perf_counter()
            p = decode(blob)
            check(p.mode != VERA, 'VeRA is used as an unmerged control')
            sites, hold = (Site*96)(), []
            for i, (scale, shift, sigma, stride) in enumerate(p.sites):
                w = self.weights[i]
                a,b = p.factors[i%4]
                r,g = np.frombuffer(a, 'i1'), np.frombuffer(b, 'i1')
                if p.alignment == ANCHOR:
                    r = r[order(w).numpy()]
                hold.append((r,g))
                sites[i] = Site(w.data_ptr(), r.ctypes.data, g.ctypes.data, scale, *w.shape,
                                p.mode, shift, sigma, stride)
            n, skip, failed = c.c_int64(), c.c_int64(), c.c_int()
            rc = self.call(sites, 96, sign, self.threads, c.byref(n), c.byref(skip), c.byref(failed))
            if rc < 0:
                raise Refusal(f'site={failed.value}, rc={rc}')
            if rc > 0:
                self.poisoned = True
                raise RuntimeError('commit failed. Discard this model instance')
            return dict(sign=sign, ms=1000*(perf_counter()-start), eligible=n.value, skipped=skip.value)

    @contextmanager
    def installed(self, blob):
        with LOCK:
            stats = [self.apply(blob, 1)]
            try:
                yield stats
            finally:
                stats.append(self.apply(blob, -1))
