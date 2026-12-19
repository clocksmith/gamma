"""The cached reader past 1,024 positions, following the checkpoint's manifest and Doppler's inkling_attention.wgsl.

Sliding layers see only the latest 1,024 positions. Every sixth block sees all of them, with no position bias at a
distance of 1,024 or more. The manifest's log scaling starts at 8,192 positions, which this reader does not reach.
"""
import torch as t

from incremental import Cache
from read_cases import need

EXTENT = 1024


def bias_and_mask(scores, bias, proj, dist, full):
    near = (dist >= 0) & (dist < EXTENT)
    scores += t.einsum('thd,dts->ths', bias, proj[:, dist.clamp(0, EXTENT - 1)] * near)
    return scores.masked_fill_(~(near | (full & (dist >= EXTENT)))[:, None, :], -t.inf)


def direct(q, k, v, bias, proj, sink, full):
    n = len(q)
    dist = t.arange(n)[:, None] - t.arange(n)[None, :]
    scores = bias_and_mask(t.einsum('thd,shd->ths', q, k) / 128**.5, bias, proj, dist, full)
    probs = t.cat([scores, sink.unsqueeze(-1)], 2).softmax(2)[:, :, :n]
    return t.einsum('ths,shd->thd', probs, v).reshape(n, -1)


class Plain:
    """No cache, for checking the cached path past the window."""
    def __init__(self):
        self.k = 0

    def conv(self, x, w, dynamic=None):
        from incremental import dense_conv
        return dense_conv(x, w, dynamic)

    def mix(self, q, k, v, bias, proj, sink):
        self.k += 1
        return direct(q, k, v, bias, proj, sink, self.k % 6 == 0)


class Long(Cache):
    def __init__(self, count, maximum):
        super().__init__(count, 1)
        need(maximum <= 8192, 'log scaling not implemented')
        self.limit = maximum
        self.grid = t.arange(maximum)

    def mix(self, q, k, v, bias, proj, sink):
        s = self.k
        self.k += 1
        full = s % 6 == 5  # blocks run in whole groups of six, so the slot gives the kind of layer
        if self.select is not None:
            if s not in self.kv:
                self.kv[s] = k.new_zeros((2, self.n, 8, self.limit, 128))
            self.kv[s][0, self.select, :, :self.current] = k[:, ::3].transpose(0, 1)
            self.kv[s][1, self.select, :, :self.current] = v[:, ::3].transpose(0, 1)
            return direct(q, k, v, bias, proj, sink, full)
        kv, n, h = self.kv[s], len(q), self.current
        kv[0, self.live, :, self.pos] = k[:, ::3]
        kv[1, self.live, :, self.pos] = v[:, ::3]
        low = 0 if full else max(0, int(self.pos.min()) - EXTENT + 1)
        old = kv[:, self.live, :, low:h]
        scores = (q.view(n, 8, 3, 128) @ old[0].transpose(-1, -2)).view(n, 24, h - low) / 128**.5
        scores = bias_and_mask(scores, bias, proj, self.distance[:, low:h], full)
        probs = t.cat([scores, sink.unsqueeze(-1)], 2).softmax(2)[:, :, :h - low]
        return (probs.reshape(n, 8, 3, h - low) @ old[1]).reshape(n, 3072)
