"""weighted.py on made-up changes and inputs. Run beside compact.py."""
import unittest

import torch

import compact
import weighted


class Weighted(unittest.TestCase):
    def setUp(self):
        g = torch.Generator().manual_seed(7)
        sites = compact.SITES[:2]
        self.keys = [(b, s) for b in range(3) for s in sites]
        # Inputs live mostly in the first 20 of 60 dimensions. Half of each change is large but reads the other 40.
        scale = torch.cat([torch.ones(20), torch.full((40,), .02)])
        x = torch.randn(4000, 60, generator=g, dtype=torch.float64) * scale.double()
        self.moments = {k: x.T @ x / len(x) for k in self.keys}
        self.pairs = {}
        for k in self.keys:
            a = torch.zeros(4, 60)
            a[:2, :20] = torch.randn(2, 20, generator=g) * .01
            a[2:, 20:] = torch.randn(2, 40, generator=g) * .05
            self.pairs[k] = a, torch.randn(40, 4, generator=g) * .02
        self.layers = [{f'self_attn.{s}.weight': (torch.randn(40, 60, generator=g) * .02).bfloat16().float() for s in sites} for _ in range(3)]

    def test_plain_inputs_give_compact_s_file(self):
        flat = {k: torch.eye(60, dtype=torch.float64) for k in self.keys}
        blob, on, off = weighted.pack(self.pairs, flat, 1500, 4)
        plain, missed = compact.pack(self.pairs, 1500, 4)
        self.assertEqual(len(blob), len(plain))
        self.assertAlmostEqual(on, missed, places=5)
        self.assertAlmostEqual(off, missed, places=5)
        self.assertEqual({k: len(v[0]) for k, v in compact.unpack(blob).items()}, {k: len(v[0]) for k, v in compact.unpack(plain).items()})

    def test_the_reported_shares_are_the_file_s(self):
        blob, on, off = weighted.pack(self.pairs, self.moments, 1500, 4)
        found = weighted.left_out(self.pairs, self.moments, compact.unpack(blob))
        self.assertAlmostEqual(found[0], on, places=6)
        self.assertAlmostEqual(found[1], off, places=6)

    def test_it_keeps_more_of_what_the_inputs_see_at_the_same_size(self):
        for limit, bits in ((900, 4), (1500, 4), (2000, 8)):
            blob, on, off = weighted.pack(self.pairs, self.moments, limit, bits)
            plain, _ = compact.pack(self.pairs, limit, bits)
            plain_on, _ = weighted.left_out(self.pairs, self.moments, compact.unpack(plain))
            self.assertLessEqual(len(blob), limit)
            self.assertLess(on, plain_on)
        self.assertLess(weighted.pack(self.pairs, self.moments, 900, 4)[1], .1)  # plain leaves out 64% on the inputs here

    def test_written_in_and_taken_out_exactly(self):
        before = [{k: v.clone() for k, v in x.items()} for x in self.layers]
        edit = compact.unpack(weighted.pack(self.pairs, self.moments, 1500, 4)[0])
        self.assertGreater(compact.apply(self.layers, edit, 1)['moved'], 1000)
        self.assertFalse(all(torch.equal(x[k], y[k]) for x, y in zip(self.layers, before) for k in x))
        compact.apply(self.layers, edit, -1)
        self.assertTrue(all(torch.equal(x[k].view(torch.int32), y[k].view(torch.int32)) for x, y in zip(self.layers, before) for k in x))


if __name__ == '__main__':
    unittest.main()
