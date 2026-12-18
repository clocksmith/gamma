"""Check exact random routing and margin accounting against enumeration."""
from itertools import combinations, product
from statistics import mean
import unittest

from diagnostics import analyze, intervals
from score import score
from test_score import fixture, finalize


class Analysis(unittest.TestCase):
    def test_each_subset(self):
        a = [-1, -1, 1, 0, -1, 1, 1, 0]
        values = sorted(sum(x+y) for x, y in product(combinations(a[:4], 2), combinations(a[4:], 2)))
        self.assertEqual(intervals(a, 4, 2), dict(mean=mean(values), interval=[values[0], values[-1]]))
        self.assertEqual(intervals([1]*240), dict(mean=60., interval=[60, 60]))

    def test_decomposition(self):
        truth, plans, model, peers = fixture()
        rows = finalize(plans, model, peers)
        report = score(rows, truth, 20)
        summary = analyze(rows, truth, report)
        for name, table in summary['choices'].items():
            self.assertEqual(sum(t['items'] for t in table.values()), 240)
            self.assertEqual(table['added']['items'], table['dropped']['items'])
            self.assertEqual(sum(t['difference'] for t in table.values()),
                             report['comparisons'][name]['net'])
