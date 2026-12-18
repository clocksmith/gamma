"""Supplemental checks with invented scores. The actual comparison remains frozen."""

from copy import deepcopy
from decimal import Decimal as D, localcontext
from itertools import product
import json
from pathlib import Path
import unittest

from check_bounds import batch, optimum, probability, score
from bound import bounded

W = json.loads((Path(__file__).resolve().parent / "used.json").read_text())["ask"]["D"]


class Bounds(unittest.TestCase):
    def test_stationary_point(self):
        with localcontext() as ctx:
            ctx.prec = 70
            weights = list(map(D, W))
            for x, y, sign in product((-60, 0, 60), (-60, 0, 60), (-1, 1)):
                q, r = probability(x), probability(y)
                p, value = optimum(q, r, sign, weights)
                self.assertGreater(p, 0)
                self.assertLess(p, 1)
                for i in range(11):
                    self.assertGreaterEqual(
                        value, score(D(i) / 10, q, r, sign, weights)
                    )
            weights[4] = D(0)
            p, _ = optimum(D(".2"), D(".75"), 1, weights)
            self.assertEqual(p, D(".475"))

    def test_unread_state_and_false_claim(self):
        rows = [
            dict(id=str(i), gap=(i - 8) / 3, second=(i - 8) * 0.23) for i in range(20)
        ]
        first = {}

        def evaluate(rid):
            first[rid] = (int(rid) - 8) * 0.06
            return first[rid]

        ranking = bounded(rows, W, evaluate)
        record = dict(path="skip", rows=rows, ranking=ranking, first=first)
        report = batch(record, W)
        self.assertGreater(len(report["skipped"]), 0)
        self.assertEqual(set(report["skipped"]), {r["id"] for r in rows} - set(first))
        self.assertGreater(report["min_slack"], 0)
        self.assertLess(report["max_error"], 1e-12)
        bad = deepcopy(record)
        bad["ranking"]["upper"][next(iter(report["skipped"]))] = -10
        with self.assertRaisesRegex(ValueError, "upper bound"):
            batch(bad, W)
        record["ranking"]["ids"].reverse()
        with self.assertRaisesRegex(ValueError, "top five"):
            batch(record, W)


if __name__ == "__main__":
    unittest.main()
