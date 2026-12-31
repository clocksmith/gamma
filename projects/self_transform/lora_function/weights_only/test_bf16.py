from pathlib import Path
import sys
import unittest
import torch as t

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from bf16 import TOP, hashed, order, pack, push, spread, steps, value, widths

bits = lambda w: w.view(t.int16).clone()
EVERY = value(t.cat([t.arange(-TOP-1, 0), t.arange(0, TOP+1)]).int())  # every finite BF16 value, both zeros


class InBF16(unittest.TestCase):
    def test_the_line_of_values(self):
        self.assertTrue(bool((value(order(EVERY)) .view(t.int16) == EVERY.view(t.int16)).all())); x = EVERY.double(); self.assertTrue(bool((x[1:] >= x[:-1]).all())); self.assertEqual(len(EVERY), 65280)

    def test_every_value_comes_back_through_a_record(self):
        small = EVERY[EVERY.float().abs() < 1e30]
        for step in (0., 1e-4, -3e-3, .7, 2.**-40):
            w = small.view(4, -1); d = t.full(w.shape, step, dtype=t.float64)
            for h in (None, hashed(w.shape, 3)):
                new = push(w, d, h); self.assertTrue(bool((new.view(4, -1).float()[:, 1:] >= new.float()[:, :-1]).all()) if h is None else True)
                lo, n = widths(new, d, h); rank = order(w)-lo; self.assertTrue(bool(((rank >= 0) & (rank < n)).all())); raw = pack(rank, n)
                lo, n = widths(new.clone(), d, h); self.assertTrue(bool((bits(value(lo+spread(raw, n)).view(w.shape)) == bits(w)).all()))

    def test_dither_keeps_the_strength(self):
        w = (t.randn(256, 1024, generator=t.Generator().manual_seed(1))*.03).to(t.bfloat16); d = t.full(w.shape, 2e-5, dtype=t.float64); mean = lambda h: float((push(w, d, h).double()-w.double()).mean()/2e-5)
        self.assertAlmostEqual(mean(hashed(w.shape, 1)), 1., delta=.05); self.assertLess(mean(None), .8)

    def test_steps_come_back_and_minus_zero_stays(self):
        w = EVERY[EVERY.float().abs() < 1e30].view(4, -1).clone(); old = bits(w); d = t.linspace(-9, 9, w.numel(), dtype=t.float64).view(w.shape)
        for h in (None, hashed(w.shape, 2)): steps(w, d, 1., h, 1); self.assertFalse(bool((bits(w) == old).all())); self.assertEqual(int((bits(w)[old == -32768] != -32768).sum()), 0); steps(w, d, 1., h, -1); self.assertTrue(bool((bits(w) == old).all()))


if __name__ == '__main__': unittest.main()
