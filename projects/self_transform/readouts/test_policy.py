"""Practice-only checks of splits, routing, adoption and budget isolation."""
import unittest
from common import order
from policy import train, choose, decide, divergence


def observation(i, same=False):
    g = 0.5 if same else (i % 7 - 2.75)
    return dict(id=f'ex{i}', gap=g, B=[g*.25, g*.6, g], C=[g*.5, g*.8, g],
                D=[g*.1, g*.5, g], E=[g*.3, g*.7, g])


def reply(row, agree=True):
    yes = .875 if (row['gap'] > 0) == agree else .125
    return dict(id=row['id'], yes=yes, vote=int(yes > .5), pair=[1-yes, yes])


class Check(unittest.TestCase):
    def setUp(self):
        self.data = [observation(i) for i in range(40)]
        self.peers = [reply(r, bool(i % 3)) for i, r in enumerate(self.data)]
        self.labels = {r['id']: 'Yes' if i % 2 else 'No' for i, r in enumerate(self.data)}
        self.model = train(self.data, self.peers, self.labels, 16)

    def test_disjoint(self):
        parts = order()
        self.assertEqual(list(map(len, parts.values())), [96, 144, 240])
        jobs = [{i[:3] for i in v} for v in parts.values()]
        self.assertEqual([len(s) for s in jobs], [8, 12, 20])
        self.assertEqual(len(set.union(*jobs)), 40)
        self.assertEqual(len(set(sum(parts.values(), []))), 480)

    def test_no_unselected_access_or_future_effect(self):
        choices = choose(self.data, self.model)
        self.assertEqual(choices[:20], choose(self.data[:20], self.model))
        called = []
        answers = {p['id']: p for p in self.peers}

        def ask(key):
            called.append(key)
            return answers[key]

        decisions = decide(choices, self.model, ask)
        self.assertEqual(set(called), {r['id'] for r in choices if any(r['selected'].values())})
        self.assertEqual(len(called), 100+50)
        self.assertEqual([r['selected'] for r in decisions], [r['selected'] for r in choices])
        for r in decisions:
            self.assertEqual(bool(r['common']), bool(r['selected']['A']))

    def test_ties(self):
        batch = [observation(i, True) for i in range(20)]
        choices = choose(batch, self.model)
        expected = sorted(r['id'] for r in batch)[:5]
        for method in choices[0]['scores']:
            self.assertEqual(sorted(r['id'] for r in choices if r['selected'][method]), expected)

    def test_no_disagreements(self):
        model = train(self.data, [reply(r) for r in self.data], self.labels, 16)
        self.assertTrue(all(w is None for w in model['take'].values()))
        plans = choose(self.data, model)
        by_id = {r['id']: reply(r, False) for r in self.data}
        for row in decide(plans, model, by_id.__getitem__):
            self.assertFalse(any(row['adopt'].values()))

    def test_fail_closed(self):
        self.assertEqual(divergence([0., 0., 0.]), 0.)
        self.assertGreater(divergence([-30., 0., 30.]), .4)
        with self.assertRaises(ValueError):
            choose(self.data[:-1], self.model)
        with self.assertRaises(ValueError):
            train(self.data, self.peers[::-1], self.labels, 16)
        with self.assertRaises(ValueError):
            choose([dict(x, gap=float('nan')) for x in self.data], self.model)
