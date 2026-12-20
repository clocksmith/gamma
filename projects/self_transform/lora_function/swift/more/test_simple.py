import unittest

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
