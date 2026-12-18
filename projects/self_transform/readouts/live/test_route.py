"""Exercise the serving boundary on synthetic rows, with no models or network."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from policy import choose, decide, train
from test_policy import observation, reply
from route import METHODS, run_round, schedule
from verify_live import compare, verify_times


class Replay(unittest.TestCase):
    def setUp(self):
        self.rows = [observation(i) for i in range(20)]
        self.peer = {r['id']: reply(r, bool(i % 3)) for i, r in enumerate(self.rows)}
        labels = {r['id']: 'No' if i % 2 else 'Yes' for i, r in enumerate(self.rows)}
        self.model = train(self.rows, list(self.peer.values()), labels, 8)
        self.events = []

    def infer(self, row, use_c):
        self.events.append(('local', use_c))
        return dict(gap=row['gap'], tokens=4, prompt_sha='practice', render_ns=3, read_ns=2 if use_c else 0,
                    **({'C': row['C']} if use_c else {}))

    def record(self, kind, data):
        self.events.append((kind, data))

    def test_batch_permissions_and_answers(self):
        plans = choose(self.rows, self.model)
        expected = decide(plans, self.model, self.peer.__getitem__)

        def ask(row):
            self.assertEqual(self.events[-1], ('attempt', row['id']))
            self.assertEqual(self.events[20][0], 'planned')
            self.events.append(('asked', row['id']))
            return self.peer[row['id']]

        for method in METHODS:
            self.events.clear()
            result = run_round(method, self.rows, self.model, self.infer,
                               lambda r: True, ask, self.record)
            scheduled = [r['id'] for r in expected if r['selected'][method]]
            self.assertEqual(self.events[:20], [('local', method == 'FC')]*20)
            self.assertEqual([i for k, i in self.events if k == 'asked'], scheduled)
            self.assertEqual([r['id'] for r in self.events[20][1] if r['selected']], scheduled)
            for a, b in zip(result['rows'], expected, strict=True):
                self.assertEqual(a['score'], b['scores'][method])
                self.assertEqual(a['selected'], b['selected'][method])
                accepted = method == 'A' or b['adopt'][method]
                vote = self.peer[b['id']]['vote'] if accepted and a['selected'] else b['local']
                self.assertEqual(a['final'], vote)
                self.assertNotIn('x', a)
                original = next(r for r in self.rows if r['id'] == a['id'])
                native = dict(original, prompt_sha='practice', tokens=4)
                peer = dict(self.peer[a['id']], tokens=8, bytes=21, prompt_sha='check', timing={})
                if a['attempted']:
                    a['helper'] = peer
                self.assertEqual(compare(a, native, peer, b, method), (0., 0.))
                with self.assertRaises(ValueError):
                    compare(dict(a, final=1-a['final']), native, peer, b, method)
                with self.assertRaises(ValueError):
                    compare(dict(a, selected=not a['selected']), native, peer, b, method)

    def test_failed_call_is_charged_and_never_changes_answer(self):
        def broken(row):
            if len(self.events) % 2:
                raise TimeoutError()
            return dict(self.peer[row['id']], pair=[1, 1])

        for arm in METHODS:
            self.events.clear()
            result = run_round(arm, self.rows, self.model, self.infer,
                               lambda r: True, broken, self.record)
            self.assertTrue(all(r['local'] == r['final'] for r in result['rows']))
            self.assertEqual(sum(r['attempted'] for r in result['rows']), 5)
            self.assertEqual(sum('call_ns' in r and 'error' in r for r in result['rows']), 5)
            self.assertEqual(sum(k == 'attempt' for k, _ in self.events), 5)

    def test_denied(self):
        data = run_round('A', self.rows, self.model, self.infer,
                         lambda r: False, lambda r: self.fail('sent'), self.record)['rows']
        self.assertEqual(sum('denied' in r for r in data), 5)
        self.assertFalse(any(r['attempted'] or r['final'] != r['local'] for r in data))

    def test_costs_do_not_overlap(self):
        by_item = dict(inference_ns=100, render_ns=5, read_ns=2, predict_ns=3,
                       attempted=True, call_ns=80, adopt_ns=4, helper=dict(socket_ns=79))
        batch = dict(rows=[by_item], ready_ns=104, rank_ns=1, plan_write_ns=3,
                     serving_ns=90, batch_ns=198)
        verify_times(batch)
        # Aggregate totals can agree even when a nested timer is impossible.
        for changed in (dict(read_ns=99), dict(helper=dict(socket_ns=81)),
                        dict(predict_ns=5), dict(adopt_ns=12)):
            with self.assertRaises(ValueError):
                verify_times(dict(batch, rows=[dict(by_item, **changed)]))
        with self.assertRaises(ValueError):
            verify_times(dict(batch, batch_ns=197))

    def test_counterbalance(self):
        runs = list(schedule())
        self.assertEqual(len(set(runs)), 9)
        for i in range(3):
            self.assertEqual({m for j, m in runs if i == j}, set(METHODS))
            self.assertEqual({m for j, m in runs[i::3]}, set(METHODS))


if __name__ == '__main__':
    unittest.main()
