"""NVFP4 weights as Inkling 2 Mini stores them: decode, encode, and MXFP8 decode.

value = E2M1 nibble (even column in the low half) * E4M3 scale per 16 columns * amax / denominator per expert.
"""
import numpy as np

NIB = np.array([0, .5, 1, 1.5, 2, 3, 4, 6, -0., -.5, -1, -1.5, -2, -3, -4, -6], np.float32)


def fp8_table():
    c = np.arange(256); e = (c >> 3) & 15; m = c & 7
    v = np.where(e == 0, m / 8 * 2.0**-6, (1 + m / 8) * 2.0 ** (e - 7.0))
    v[(c & 127) == 127] = np.nan
    return np.where(c >> 7, -v, v).astype(np.float32)


FP8 = fp8_table()
POS = FP8[:127].astype(np.float64)  # codes 0..126, rising
MID = (NIB[:7].astype(np.float64) + NIB[1:8]) / 2


def unpack(w):
    out = np.empty(w.shape[:-1] + (w.shape[-1] * 2,), np.uint8)
    out[..., ::2] = w & 15; out[..., 1::2] = w >> 4
    return out


def pack(n):
    return (n[..., ::2] | n[..., 1::2] << 4).astype(np.uint8)


def decode(w, s, amax, den):
    x = NIB[unpack(w)].reshape(*s.shape, 16).astype(np.float64)
    return (x * FP8[s][..., None] * (float(amax) / float(den))).reshape(s.shape[0], -1)


def decode_mxfp8(w, s):
    return (FP8[w].astype(np.float64).reshape(*s.shape, 32) * 2.0 ** (s.astype(np.int64) - 127)[..., None]).reshape(s.shape[0], -1)


def nearest(v, table):
    """Index of the nearest entry of a rising table; a tie takes the even index."""
    hi = np.clip(np.searchsorted(table, v), 1, len(table) - 1); lo = hi - 1
    a, b = v - table[lo], table[hi] - v
    return np.where((a < b) | ((a == b) & (lo % 2 == 0)), lo, hi)


def nibbles(x, step):
    """x: blocks of 16; step: true size of 1.0 in each block. Zero step gives zeros."""
    r = np.divide(np.abs(x), step[..., None], out=np.zeros_like(x), where=step[..., None] > 0)
    q = nearest(np.minimum(r, 6), NIB[:8].astype(np.float64)).astype(np.uint8)
    return q | (np.signbit(x) << 3).astype(np.uint8)


def encode(x, den=2688.0, search=0):
    """x: rows by columns of one expert. search: also try this many smaller scales, keep the least squared error."""
    x = np.asarray(x, np.float64); amax = np.float32(np.abs(x).max()); outer = float(amax) / den
    b = x.reshape(x.shape[0], -1, 16)
    first = nearest(np.minimum(np.abs(b).max(-1) / 6 / outer, POS[-1]), POS)
    best = first.copy(); q = nibbles(b, POS[first] * outer)
    if search:
        err = ((NIB[q] * (POS[first] * outer)[..., None] - b) ** 2).sum(-1)
        for d in range(-search, 2):
            if d == 0: continue
            c = np.clip(first + d, 0, 126); p = nibbles(b, POS[c] * outer)
            e = ((NIB[p] * (POS[c] * outer)[..., None] - b) ** 2).sum(-1)
            k = e < err; err[k] = e[k]; best[k] = c[k]; q[k] = p[k]
    return pack(q.reshape(x.shape)), best.astype(np.uint8), amax, np.float32(den)
