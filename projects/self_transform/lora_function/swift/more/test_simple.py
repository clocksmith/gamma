import unittest

import numpy as np
import torch

import simple

WORDS, THINK, END, START = 9, 7, 8, [1, 2, 3]
SPECIAL = [THINK, END, 5, 6]


class Toy:
    """Next-token scores that depend on everything read so far."""

    def __init__(self, seed):
        g = torch.Generator().manual_seed(seed)
        self.d = {'lm_head.weight': torch.eye(WORDS)}
        self.mix = torch.randn(64, WORDS, WORDS, generator=g)

    def read(self, ids):
        rows = [self.mix[n][t] + 0.5 * self.mix[n, :, sum(ids[:n + 1]) % WORDS] for n, t in enumerate(ids)]
        h = torch.stack(rows)
        h[:, THINK] = -9
        h[:, END] -= 2
        return h

    def top(self, h):
        return (h @ self.d['lm_head.weight'].T).argmax(1).tolist()


def decode(model, cap):
    ids, thought = START + [THINK], []
    while True:
        token = model.top(model.read(ids)[-1:])[0]
        if token == END:
            return thought, True
        thought.append(token)
        if len(thought) == cap:
            return thought, False
        ids.append(token)


class Simple(unittest.TestCase):
    def test_one_stock_thought_gives_every_cap_and_push(self):
        shorter = 0
        for seed in range(40):
            model = Toy(seed)
            stock, closed = decode(model, 50)
            gaps = simple.margins(model, START, SPECIAL, stock)
            self.assertEqual(len(gaps), len(stock) + 1)
            self.assertTrue(all(g > 0 for g in gaps[:-1]) and (gaps[-1] < 0 or not closed))
            for cap in (1, 4, 50):
                self.assertEqual(decode(model, cap)[0], stock[:cap])
            for bias in (0, 0.5, 1.5, 4):
                with simple.Pushed(model, END, bias):
                    live = decode(model, 50)[0]
                cut = stock[:simple.pushed(gaps[:len(stock) + closed], bias)]
                self.assertEqual(live, cut)
                shorter += len(cut) < len(stock)
            self.assertEqual(decode(model, 50)[0], stock)  # the push is gone again
        self.assertGreater(shorter, 40)

    def test_exact_push_at_the_rounding_edge(self):
        # A push equal to the rounded margin at a choice: the rounded margin can be wrong there, the exact rule may not.
        tried = 0
        for seed in range(40):
            model = Toy(seed)
            stock, closed = decode(model, 50)
            h = model.read(START + [THINK] + stock)[len(START):]
            records = simple.scored(h @ model.d['lm_head.weight'].T, END)[:len(stock) + closed]
            self.assertEqual(simple.kept(records, 0.0, END), len(stock))
            for own, other, _ in records:
                bias = float(np.float32(other) - np.float32(own))
                if bias <= 0:
                    continue
                with simple.Pushed(model, END, bias):
                    live = decode(model, 50)[0]
                self.assertEqual(live, stock[:simple.kept(records, bias, END)])
                tried += 1
        self.assertGreater(tried, 200)

    def test_stops_adds_in_float32_and_breaks_ties_by_token(self):
        # The case a reviewing agent built: the rounded margin equals the push, the float32 sum ties the other token.
        tie = (12.052000045776367, 32.00199890136719, 3)
        self.assertEqual(float(np.float32(tie[1]) - np.float32(tie[0])), 19.94999885559082)
        self.assertFalse(simple.stops(tie, 19.95, END))  # a lower token wins the tie, so the thought goes on
        self.assertTrue(simple.stops(tie[:2] + (END + 1,), 19.95, END))  # the end token is lower, so it wins
        self.assertEqual(simple.pushed([19.94999885559082], 19.95), 0)  # the rounded margin says stop either way
        # Another reviewer's case with no tie: the margin rounds up past the push, the sum rounds above the other score.
        up = (-10.0, float(np.float32(9.95)), 3)
        self.assertEqual(float(np.float32(up[1]) - np.float32(up[0])), 19.950000762939453)
        self.assertEqual(simple.pushed([19.950000762939453], 19.95), 1)  # the rounded margin says go on
        self.assertTrue(simple.stops(up, 19.95, END))  # a live push stops
        self.assertFalse(simple.stops((1.0, 2.0, 3), 0.0, END))
        self.assertTrue(simple.stops((2.0, 1.0, 3), 0.0, END))

    def test_opening_kept_apart(self):
        watched = simple.Watched(None, END)
        watched.calls = [[(1.0, 9.0, THINK)], [(2.0, 8.0, THINK)]] + [[(0.5, 4.0, 1), (0.5, 4.0, 2)]] + [[(0.0, 1.0, 1)]] * 2
        self.assertEqual(watched.gaps([1, 1], [3, 3]), [[(0.5, 4.0, 1)], [(0.5, 4.0, 2)]])
        self.assertEqual(watched.openings, [(1.0, 9.0, THINK), (2.0, 8.0, THINK)])
        self.assertTrue(simple.stops(watched.openings[1], 6.5, END))  # this push would skip the second thought

    def test_calls_sorted_by_request(self):
        # Three requests decoded together: thoughts of 2, 0 and 3 tokens, the last one cut at 3, and two-token answers.
        watched = simple.Watched(None, END)
        choices, steps = [3, 1, 3], [8, 6, 9]
        watched.calls = [[0.0]] * 3 + [[1, 10, 20], [2, 21], [3, 22]] + [[0.0]] * 3
        self.assertEqual(watched.gaps(choices, steps), [[1, 2, 3], [10], [20, 21, 22]])
        watched.calls = watched.calls + [[0.0]]
        with self.assertRaises(ValueError):
            watched.gaps(choices, steps)

    def test_steps(self):
        self.assertEqual(simple.steps(10, dict(answer=[1, 2, 3])), 17)


if __name__ == '__main__':
    unittest.main()
