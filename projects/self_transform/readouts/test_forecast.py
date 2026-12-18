import unittest

from forecast import evaluate
from test_score import fixture, finalize


class SignedGain(unittest.TestCase):
    def test_exact_gains(self):
        truth, plans, model, peers = fixture()
        rows = finalize(plans, model, peers)
        for r in rows:
            t = int(truth[r['id']] == 'Yes')
            r['scores']['FC'] = int(r['peer'] == t)-int(r['local'] == t)
            r['scores']['F0'] = 0
        data = evaluate(rows, truth)
        self.assertEqual(data['FC']['all']['squared_error'], 0)
        for r in data['F0'].values():
            self.assertEqual(r['squared_error'], r['zero_squared_error'])
        for q in data.values():
            self.assertEqual(q['all']['actual_net'], q['chosen']['actual_net'] + q['skipped']['actual_net'])
        self.assertEqual(data['F0']['positive_chosen']['n'], 0)
