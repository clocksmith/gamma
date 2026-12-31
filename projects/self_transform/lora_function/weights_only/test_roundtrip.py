from pathlib import Path
import sys
import unittest
import torch as t

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from roundtrip import GRID, shear

TABLE = (t.arange(4096).double()*2*t.pi/4096).sin().mul(1 << 15).round().long()
edit = lambda rows, half, seed=1: dict(row=t.randint(-7, 8, (rows,), generator=t.Generator().manual_seed(seed)), left=t.randint(-7, 8, (half,), generator=t.Generator().manual_seed(seed+1)),
                                       right=t.randint(-7, 8, (half,), generator=t.Generator().manual_seed(seed+2)), gain=t.tensor(256), table=TABLE)
bits = lambda w: w.view(t.int32).clone()


class Shear(unittest.TestCase):
    def test_every_bit_comes_back(self):
        w = (t.randn(64, 128, generator=t.Generator().manual_seed(5))*.05).to(t.bfloat16).float(); w[0, 0], w[1, 70], w[2, 3] = -0., 2.**-30, 0.; old, e = bits(w), edit(64, 64)
        moved, alone = shear(w, e, 1); self.assertGreater(moved, 1000); self.assertGreaterEqual(alone, 4); self.assertFalse(bool((bits(w) == old).all()))
        for i, j in ((0, 0), (0, 64), (1, 70), (1, 6)): self.assertEqual(int(bits(w)[i, j]), int(old[i, j]))  # minus zero, off the grid, and their partners
        shear(w, e, -1); self.assertTrue(bool((bits(w) == old).all()))

    def test_a_weight_that_lands_on_zero_comes_back(self):
        x = t.tensor([[4096.]]).double()/GRID; e = dict(row=t.tensor([4]), left=t.tensor([0]), right=t.tensor([5]), gain=t.tensor(256), table=TABLE)
        e['table'] = TABLE.clone(); e['table'][2] = 1 << 15; w = t.cat([x, t.tensor([[-40.]]).double()/GRID], 1).float(); old = bits(w)
        shear(w, e, 1); self.assertEqual(float(w[0, 1]), 0.); shear(w, e, -1); self.assertTrue(bool((bits(w) == old).all()))

    def test_refuses_what_it_cannot_undo(self):
        e = edit(2, 2); w = t.ones(2, 4)
        for bad in (w.to(t.bfloat16), t.ones(2, 3), t.full((2, 4), float('nan'))):
            with self.assertRaises(ValueError): shear(bad, e, 1)
        top = t.full((1, 2), 2-2.**-23); old = bits(top); table = t.full((4096,), 1 << 15)
        with self.assertRaises(OverflowError): shear(top, dict(row=t.tensor([4]), left=t.tensor([5]), right=t.tensor([5]), gain=t.tensor(256), table=table), 1)
        self.assertTrue(bool((bits(top) == old).all()))


if __name__ == '__main__': unittest.main()
