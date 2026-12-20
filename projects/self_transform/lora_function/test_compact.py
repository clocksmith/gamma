import unittest

import torch

import compact


class Compact(unittest.TestCase):
    def setUp(self):
        g = torch.Generator().manual_seed(3)
        scale = torch.tensor([4., 2., 1., .1])
        self.pairs = {(b, s): (torch.randn(4, 60, generator=g) * .01, torch.randn(40, 4, generator=g) * scale * (1 + b) * .02)
                      for b in range(3) for s in compact.SITES[:2]}
        self.layers = [{f'self_attn.{s}.weight': (torch.randn(40, 60, generator=g) * .02).bfloat16().float() for s in compact.SITES[:2]} for _ in range(3)]

    def test_directions_rebuild_the_change(self):
        for a, b in self.pairs.values():
            u, s, v = compact.directions(a, b)
            self.assertTrue(torch.allclose((u * s) @ v, (b.double() @ a.double()), atol=1e-12))
            self.assertTrue((s[:-1] >= s[1:]).all())

    def test_file_says_what_it_leaves_out_and_fits(self):
        last = 1.
        for bits, limit in ((1, 400), (2, 1200), (4, 2400), (8, 4000)):
            blob, missed = compact.pack(self.pairs, limit, bits)
            self.assertLessEqual(len(blob), limit)
            edit = compact.unpack(blob)
            self.assertEqual(len(blob), compact.HEAD.size + 32 + sum(compact.size((40, 60), len(v[0]), bits) for v in edit.values()))
            error = total = 0.
            for k, (a, b) in self.pairs.items():
                want = b.double() @ a.double()
                gain, left, right = edit.get(k, (torch.zeros(1).double(), torch.zeros(1, 40), torch.zeros(1, 60)))
                error += float((want - (left.double().T * gain) @ right.double()).square().sum())
                total += float(want.square().sum())
            self.assertAlmostEqual(error / total, missed, places=6)
            self.assertLess(missed, last)
            last = missed
        self.assertLess(last, .01)

    def test_writes_the_weights_and_undoes_every_bit(self):
        self.layers[0]['self_attn.q_proj.linear.weight'][3, 4] = 2. ** -30  # off the grid: left alone both ways
        self.layers[0]['self_attn.q_proj.linear.weight'][5, 6] = -0.
        before = [{k: v.clone() for k, v in x.items()} for x in self.layers]
        edit = compact.unpack(compact.pack(self.pairs, 3000, 4)[0])
        seen = compact.apply(self.layers, edit, 1)
        self.assertGreaterEqual(seen['off_grid'], 2)
        self.assertGreater(seen['moved'], 10000)
        for (b, s), (gain, left, right) in edit.items():
            name = f'self_attn.{s}.weight'
            got, want = self.layers[b][name] - before[b][name], ((left.double().T * gain) @ right.double()).float()
            self.assertLess(float((got - want).abs().median()), 2. ** -23)
        compact.apply(self.layers, edit, -1)
        self.assertTrue(all(torch.equal(x[k].view(torch.int32), y[k].view(torch.int32)) for x, y in zip(self.layers, before) for k in x))

    def test_refuses_damage_and_overflow(self):
        blob = bytearray(compact.pack(self.pairs, 3000, 4)[0])
        edit = compact.unpack(bytes(blob))
        blob[50] ^= 1
        with self.assertRaises(ValueError):
            compact.unpack(bytes(blob))
        big = {k: (v[0] * 1e6, *v[1:]) for k, v in edit.items()}
        with self.assertRaises(OverflowError):
            compact.apply(self.layers, big, 1)

    def test_a_refused_file_leaves_no_matrix_changed(self):
        edit = compact.unpack(compact.pack(self.pairs, 3000, 4)[0])
        last = list(edit)[-1]
        edit[last] = (edit[last][0] * 1e6, *edit[last][1:])
        before = [{k: v.clone() for k, v in x.items()} for x in self.layers]
        with self.assertRaises(OverflowError):
            compact.apply(self.layers, edit, 1)
        self.assertTrue(all(torch.equal(x[k], y[k]) for x, y in zip(self.layers, before) for k in x))

    def test_fingerprint_sees_every_bit(self):
        keys = [(0, compact.SITES[0]), (1, compact.SITES[1])]
        first = compact.fingerprint(self.layers, keys)
        w = self.layers[1][f'self_attn.{compact.SITES[1]}.weight']
        old = w[0, 0].item()
        w[0, 0] = torch.nextafter(w[0, 0], torch.tensor(1.))
        self.assertNotEqual(compact.fingerprint(self.layers, keys)[keys[1]], first[keys[1]])
        self.assertEqual(compact.fingerprint(self.layers, keys)[keys[0]], first[keys[0]])
        w[0, 0] = old
        self.assertEqual(compact.fingerprint(self.layers, keys), first)
        w[0, 1] = 0.
        zero = compact.fingerprint(self.layers, keys)[keys[1]]
        w[0, 1] = -0.
        self.assertNotEqual(compact.fingerprint(self.layers, keys)[keys[1]], zero)


if __name__ == '__main__':
    unittest.main()
