"""Which weights each block call sees, on a stand-in model. ask-time parity against the plain installer runs on the real one."""
import sys
import types
import unittest

import torch

import adapter


class Folded:
    passes = 3

    def block(self, i):
        self.seen.append((i, float(self.layers[i]['self_attn.v_proj.linear.weight'][0, 0])))

    def pinned(self, ids):  # helper_screen/passes.py leaves the base class behind like this
        self.__class__ = Folded
        return ids

    def read(self, ids):
        return torch.tensor([v for _, v in self.run()])

    def run(self):
        self.seen = []
        for i in [*range(6), *list(range(6, 18)) * 3, *range(18, 24)]:
            self.block(i)
        return self.seen


sys.modules['passes'] = types.SimpleNamespace(Folded=Folded)
import switch  # noqa: E402


class Switch(unittest.TestCase):
    def setUp(self):
        self.model = switch.Switched()
        self.model.layers = [{'self_attn.v_proj.linear.weight': torch.zeros(1024, 2304)} for _ in range(24)]
        self.before = [x['self_attn.v_proj.linear.weight'] for x in self.model.layers]
        self.pairs = {(b, 'v_proj.linear'): (torch.ones(1, 2304), torch.ones(1024, 1)) for b in range(24)}

    def test_each_pass_follows_the_mask(self):
        for mask in ('111', '110', '101', '010', '000'):
            self.model.switch(self.pairs, mask)
            for _ in range(2):  # a second read must start over
                got = [v for _, v in self.model.run()]
                want = [1.] * 6 + [float(m) for m in mask for _ in range(12)] + [1.] * 6
                self.assertEqual(got, want, mask)
                self.assertEqual(''.join(self.model.visits), ''.join(m * 12 for m in mask))
            self.model.clear()
            self.assertEqual({v for _, v in self.model.run()}, {0.})
            self.assertTrue(all(x['self_attn.v_proj.linear.weight'] is y for x, y in zip(self.model.layers, self.before)))

    def test_survives_the_parity_check(self):
        self.model.pinned([1])
        self.assertIs(type(self.model), switch.Switched)
        self.assertTrue(all(switch.verify(self.model, self.pairs, [[1]]).values()))
        self.model.switch(self.pairs, '110')
        with self.assertRaises(ValueError):
            self.model.pinned([1])

    def test_refuses_a_bad_mask(self):
        for mask in ('11', '1121', '12a'):
            with self.assertRaises(ValueError):
                self.model.switch(self.pairs, mask)


if __name__ == '__main__':
    unittest.main()
