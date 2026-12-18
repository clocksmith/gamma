"""No model, network, or evaluation cases. Include saturation, ties and unread states."""

import copy
from itertools import product
import math
from pathlib import Path
import random
import unittest

from panel import read
from bound import ceiling, priority, ranking, bounded
from compare import compute, compare, schedule

W = read(Path(__file__).resolve().parents[1] / "readouts/evidence/model.json")["ask"]["D"]


class Screening(unittest.TestCase):
    def test_extreme(self):
        xs = [-1.0e6, -60.0, -38.0, -4.0, -1.0e-16, 0.0, 1.0e-16, 2.0, 36.0, 60.0, 1.0e6]
        for g, a, b in product(xs, repeat=3):
            self.assertLessEqual(priority(g, a, b, W), ceiling(g, b, W))
        with self.assertRaises(ValueError):
            ceiling(0, math.nan, W)

    def test_consistent(self):
        rng = random.Random(7)
        skips = 0
        for k in range(240):
            rows = [dict(id=str(i), gap=rng.gauss(0, 2), second=rng.gauss(0, 3)) for i in range(20)]
            first = {r["id"]: rng.gauss(0, 2) for r in rows}
            full = {r["id"]: priority(r["gap"], first[r["id"]], r["second"], W) for r in rows}
            got = bounded(rows, W, first.pop)
            self.assertEqual(ranking(full), got["ids"])
            self.assertEqual(set(got["order"]), set(full) - set(first))
            skips += len(first)
        self.assertGreater(skips, 0)

    def test_ties(self):
        rows = [dict(id=str(i), gap=0.0, second=0.0) for i in reversed(range(20))]
        result = bounded(rows, W, lambda _: 0.0)
        self.assertEqual(result["ids"], sorted(r["id"] for r in rows)[:5])
        self.assertEqual(len(result["order"]), 20)

    def test_physical_boundary(self):
        batch = [dict(id=str(i), gap=(i - 8) / 3) for i in range(20)]
        calls = []

        def local(r):
            meta = dict(
                **r, C=[1, 2, r["gap"]], tokens=30, tap_bytes=12, prompt_sha="x", render_ns=1, C_ns=1
            )
            return meta, r["gap"] * 0.2, r["gap"] * 0.7

        def coda(x):
            calls.append(x)
            return x

        for i in (0, 1):
            results = []
            for name in schedule(i):
                calls.clear()
                result = compute(batch, name, W, local, coda)
                self.assertEqual(20 + len(result["first"]), len(calls))
                results.append(result)
            full, small = compare(*results, W)
            self.assertEqual(full["ranking"]["ids"], small["ranking"]["ids"])
            self.assertLess(len(small["first"]), 20)
            stolen = copy.deepcopy(small)
            for r in full["rows"]:
                if r["id"] not in small["first"]:
                    stolen["first"][r["id"]] = full["first"][r["id"]]
                    break
            with self.assertRaises(ValueError):
                compare(full, stolen, W)
            small["ranking"]["ids"].reverse()
            with self.assertRaises(ValueError):
                compare(full, small, W)
