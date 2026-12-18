"""Information boundaries, removal and deterministic open-record replay."""
import json
import unittest

from replay import ROOT, Strategy, audit_removal, batches, prepare, replies, simulate, study


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        order, cls.rows, _ = prepare()
        cls.peer, cls.truth = replies(order)

    def test_order_and_access(self):
        log = []

        def ask(key):
            log.append(('ask', key))
            return self.peer[key]

        def verify(key):
            self.assertEqual(log[-1], ('ask', key))
            log.append(('verify', key))
            return self.truth[key]

        trace = simulate(self.rows, 'carry', True, ask, verify)
        self.assertEqual(len(trace), 32)
        self.assertEqual([('ask', x['id']) for x in trace if x['id']], log[::2])
        for (_, _, rows), event in zip(batches(self.rows), trace, strict=True):
            if event['id']:
                self.assertIn(event['id'], {r.uid for r in rows})

    def test_unseen_labels_and_answers(self):
        run = lambda a, v: simulate(self.rows, 'carry', True, a, v)
        original = run(self.peer.__getitem__, self.truth.__getitem__)
        called = {r['id'] for r in original if r['id']}
        limited = {k: self.peer[k] for k in called}
        labels = {k: self.truth[k] for k in called}
        self.assertEqual(original, run(limited.__getitem__, labels.__getitem__))
        first = next(i for i, r in enumerate(original) if r['id'])
        other = run(self.peer.__getitem__, lambda k: '11' if self.truth[k] != '11' else '00')
        self.assertEqual(original[:first+1], other[:first+1])
        opposite = run(lambda k: ('11' if self.peer[k][0] != '11' else '00', 0, 0),
                       self.truth.__getitem__)
        self.assertEqual(original[first]['id'], opposite[first]['id'])

    def test_removal_and_reset(self):
        records = [(r, self.peer[r.uid][0], self.truth[r.uid]) for r in self.rows[:40]]
        policy = Strategy()
        for triple in records:
            policy.add(*triple)
        audit_removal(policy, records)
        self.assertEqual(len(policy.book), 40)
        original = simulate(self.rows, 'reset', True, self.peer.__getitem__, self.truth.__getitem__)
        modified = simulate(self.rows, 'reset', True, self.peer.__getitem__,
                            lambda k: '11' if k[:3] <= 'j05' else self.truth[k])
        self.assertEqual(original[8:], modified[8:])

    def test_receipts(self):
        report, traces = study()
        self.assertEqual(report, json.loads((ROOT/'report.json').read_text()))
        for name in ('confidence', 'disagreement', 'calibrated'):
            self.assertEqual(len(set(traces['warnings'][name])), 55)
            self.assertEqual([v['id'] for v in traces['batches'][name]],
                             [v['id'] for v in traces['batches'][name+'_learn']])
        self.assertEqual(json.loads(json.dumps(traces)), json.loads((ROOT/'traces.json').read_text()))


if __name__ == '__main__':
    unittest.main()
