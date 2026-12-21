"""record.py's probe and turn layout on made-up matrices. Needs torch only."""
import unittest

import torch

import record


class Record(unittest.TestCase):
    def setUp(self):
        record.Probe.sums.clear()
        g = torch.Generator().manual_seed(2)
        self.w = {s: torch.randn(5, 3, generator=g) for s in record.SITES[:2]}
        self.layers = [{f'self_attn.{s}.weight': w for s, w in self.w.items()}]
        self.a = torch.randn(7, 3, generator=g, dtype=torch.float64).float()

    def test_every_product_with_the_transpose_is_counted_and_nothing_else_changes(self):
        kept = record.watched(self.layers, [(0, s) for s in self.w])
        p, q = (self.layers[0][f'self_attn.{s}.weight'] for s in self.w)
        with torch.inference_mode():
            outs = [self.a @ p.T, (self.a * 2) @ p.T, torch.matmul(self.a, p.T), self.a.view(7, 1, 3) @ q.T, q.T.T @ self.a.T]
        self.assertTrue(all(type(y) is torch.Tensor for y in outs))
        self.assertTrue(torch.equal(outs[0], self.a @ self.w['q_proj.linear'].T))
        sums = {e[0]: e for e in record.Probe.sums.values()}
        x = self.a.double()
        self.assertEqual(sums[0, 'q_proj.linear'][2], 21)
        self.assertTrue(torch.allclose(sums[0, 'q_proj.linear'][1], 6 * x.T @ x))
        self.assertEqual(sums[0, 'k_proj.linear'][2], 7)
        record.restore(self.layers, kept)
        self.assertTrue(all(self.layers[0][f'self_attn.{s}.weight'] is w for s, w in self.w.items()))

    def test_the_turn_is_laid_out_as_think_serve_feeds_it(self):
        special = (1, 2, 3, 4)
        self.assertEqual(record.sequence([9, 9], [7], dict(think=dict(started=True)), [5, 6], special), [9, 9, 1, 5, 6, 2, 3, 4, 7])
        self.assertEqual(record.sequence([9, 9], [7], dict(think=dict(started=False)), [], special), [9, 9, 4, 7])


if __name__ == '__main__':
    unittest.main()
