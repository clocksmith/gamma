import unittest

import torch as t
from screen import apply, packet, raw, replay, sparse, dense, answer, MOVES


class TestScreen(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(1)
        self.base = t.ones(2, 2304, dtype=t.bfloat16) / 64

    def test_all_directions(self):
        w = self.base.clone()
        ops = [(i, *p) for i, p in enumerate(MOVES)]
        for op in ops:
            apply(w, op, 1)
        out, trace = replay(self.base, packet(ops))
        self.assertEqual(raw(out), raw(w))
        self.assertEqual(len(trace), 7)
        with self.assertRaises(AssertionError):
            replay(self.base, packet(ops + ops))

    def test_inexact_rejected_atomically(self):
        self.base[1, 7] = 16.0
        before = raw(self.base)
        with self.assertRaises(ValueError):
            apply(self.base, (7, 1, -1), 1)
        self.assertEqual(raw(self.base), before)
        with self.assertRaises(ValueError):
            apply(self.base, (2304, 1, 0), 1)

    def test_fit_synthetic(self):
        gen = t.Generator().manual_seed(42)
        x = t.randn(24, 2304, dtype=t.float64, generator=gen)
        y = t.sign(x[:, 0])
        mask = t.arange(len(x)) < 12
        for fixed in (False, True):
            w, extra = sparse(x, y, mask, self.base, 1.0, fixed)
            out, trace = replay(self.base, bytes.fromhex(extra["packet"]))
            self.assertEqual(raw(out), raw(w))
            self.assertEqual(len(trace), 49)
            self.assertGreater(int((answer(x, w)[mask] == (y[mask] > 0)).sum()), 6)
        w = dense(x, y, mask, self.base, 1.0)
        self.assertTrue(t.equal(answer(x, w)[mask], y[mask] > 0))


if __name__ == "__main__":
    unittest.main()
