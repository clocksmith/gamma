"""Invented votes only. No model output."""
import unittest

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


if __name__ == '__main__':
    unittest.main()
