"""End-to-end synthetic construction. No data from the evaluation jobs."""
import copy
import unittest
import independent
from policy import choose, train, decide, join, ARMS
from common import order
from score import score
from test_policy import observation, reply


def fixture():
    ids = order()['test']
    source = [dict(observation(i), id=j) for i, j in enumerate(ids)]
    peers = [reply(r, bool(i % 3)) for i, r in enumerate(source)]
    truth = {j: ('Yes' if i % 5 >= 3 else 'No') for i, j in enumerate(ids)}
    model = train(source, peers, truth, 96)
    picks = choose(source, model)
    return truth, picks, model, peers


def finalize(picks, model, peers):
    lookup = {r['id']: r for r in peers}
    return join(decide(picks, model, lookup.__getitem__), peers)


class EndToEnd(unittest.TestCase):
    def test_scorers(self):
        truth, plans, model, peers = fixture()
        records = finalize(plans, model, peers)
        summary = score(records, truth, 20)
        self.assertEqual(summary['summary'],
                         independent.grade(records, *independent.reconstruct(records), truth))
        self.assertTrue(all(r['calls'] == 60 for r in summary['summary']['methods'].values()))
        self.assertTrue(all(r['calls'] <= 60 for r in summary['positive_only'].values()))
        for method in ARMS:
            r = summary['summary']['methods'][method]
            self.assertLessEqual(r['gated']['repairs'], r['possible_repairs'])
            self.assertLessEqual(r['gated']['losses'], r['possible_losses'])
            self.assertLessEqual(r['gated']['correct'], summary['cap_ceiling'])

    def test_unavailable_peer(self):
        truth, plans, model, peers = fixture()
        records = finalize(plans, model, peers)
        for m in ARMS:
            other = copy.deepcopy(peers)
            for r, p in zip(other, plans, strict=True):
                if not p['selected'][m]:
                    r.update(pair=r['pair'][::-1], yes=1-r['yes'], vote=1-r['vote'])
            changed = finalize(plans, model, other)
            self.assertEqual([r['adopt'][m] for r in records], [r['adopt'][m] for r in changed])
            # Other routers can see a changed reply, so only their paired contrasts may differ.
            def own(rows):
                found = score(rows, truth, 20)['summary']['methods'][m]
                for key in ('always', 'gated'):
                    del found[key]['paired']
                return found
            self.assertEqual(own(records), own(changed))

    def test_wrong_selected(self):
        _, p, model, peer = fixture()
        records = finalize(p, model, peer)
        records[3]['selected']['A'] ^= 1
        with self.assertRaises(ValueError):
            independent.reconstruct(records)

    def test_complete_agreement(self):
        truth, p, model, peer = fixture()
        for i, plan in enumerate(p):
            peer[i] = reply(plan)
        records = finalize(p, model, peer)
        report = score(records, truth, 20)
        self.assertFalse(report['screen'])
        self.assertEqual(report['summary']['local']['correct'], report['cap_ceiling'])
