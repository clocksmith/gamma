"""Invented votes only. No model output."""
import unittest

from assemble import assemble
from report import by_job, clustered
from score import decide, grade


def case(n_jobs, base_right, arm_right):
    requests, key, local, calls = [], {}, [], []
    for j in range(n_jobs):
        for i in range(4):
            rid = f'j{j:02d}-{i:02d}'
            requests.append(dict(id=rid, options=['a', 'b'], rule='r', item='t'))
            key[rid] = 'a'
            local.append(dict(id=rid, choice=[1, 1, 0 if (j, i) in base_right else 1]))
            calls.append(dict(id=rid, choice=0 if (j, i) in arm_right else 1))
    return requests, key, local, dict(helper=calls)


class Score(unittest.TestCase):
    def test_margin(self):
        base = {(0, 0), (0, 1), (1, 0)}
        arm = {(0, 0), (1, 0), (1, 1), (1, 2), (2, 0)}
        report = grade(*case(3, base, arm))
        helper = report['arms']['helper']
        self.assertEqual((report['requests'], report['base'], helper['correct']), (12, 3, 5))
        self.assertEqual((helper['repairs'], helper['losses'], helper['net']), (3, 1, 2))
        self.assertEqual(helper['errors'], 1.0)
        self.assertEqual(helper['without_one_job'], [0, 3])
        self.assertEqual(helper['jobs'], dict(led=2, tied=0, trailed=1))
        self.assertEqual(report['arms']['inkling-1']['net'], -3)

    def test_decision_needs_both_sets(self):
        strong = grade(*case(3, set(), {(j, i) for j in range(3) for i in range(4)}))
        weak = grade(*case(3, {(0, 0)}, {(0, 0), (0, 1)}))
        behind = grade(*case(3, {(0, 0)}, set()))
        self.assertTrue(decide(strong, weak)['helper']['passed'])
        self.assertFalse(decide(weak, strong)['helper']['passed'])
        self.assertFalse(decide(strong, behind)['helper']['passed'])


class Assemble(unittest.TestCase):
    def test_disputed_items_and_short_jobs_leave(self):
        def job(name):
            return dict(id=name, title='t', rule='r', options=['a', 'b'],
                        items=[dict(text=f'{name} {i}', answer='a') for i in range(12)])
        judged = {f'{name}-{i:02d}': 'a' for name in ('x01', 'x02') for i in range(1, 13)}
        judged['x01-03'] = 'b'
        judged['x02-01'] = judged['x02-02'] = 'unclear'
        del judged['x02-12']
        kept, removed, jobs = assemble(dict(jobs=[job('x01'), job('x02')]), judged)
        self.assertEqual(jobs, ['x01'])
        self.assertEqual(len(kept), 11)
        self.assertEqual(len(removed), 13)
        self.assertEqual([r['id'] for r in kept][:2], ['x01-01', 'x01-02'])
        self.assertNotIn('x01-03', {r['id'] for r in kept})


class Clustered(unittest.TestCase):
    def test_two_swept_jobs_are_weak_evidence_by_job(self):
        ids = [f'j{j:02d}-{i:02d}' for j in range(20) for i in range(12)]
        base = {i: False for i in ids}
        arm = {i: i.startswith(('j00', 'j01')) for i in ids}
        self.assertEqual(clustered(arm, base), 1.453)
        self.assertEqual(clustered(base, base), 0.0)


class ByJob(unittest.TestCase):
    def test_counts_each_arm_inside_each_job(self):
        ids = [f'j{j:02d}-{i:02d}' for j in range(2) for i in range(12)]
        marks = {'inkling-3': {i: i.endswith(('-01', '-02')) for i in ids},
                 'think': {i: i.startswith('j01') for i in ids}}
        self.assertEqual(by_job(marks), {'j00': {'inkling-3': 2, 'think': 0}, 'j01': {'inkling-3': 2, 'think': 12}})


if __name__ == '__main__':
    unittest.main()
