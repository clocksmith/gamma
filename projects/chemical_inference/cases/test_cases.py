"""Checks on the development cases. Standard library only."""
from __future__ import annotations

import itertools
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_dev  # noqa: E402


def is_planar_by_edge_count(n: int, edges: int, bipartite: bool) -> bool:
    """Necessary condition only: a planar graph has at most 3n - 6 edges, 2n - 4 if bipartite."""
    return edges <= (2 * n - 4 if bipartite else 3 * n - 6)


class DevelopmentCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = make_dev.build()

    def test_written_files_are_current(self):
        self.assertEqual(make_dev.main(["--check"]), 0)

    def test_graphs(self):
        self.assertEqual(len(make_dev.k33()), 9)
        self.assertEqual(len(set(make_dev.petersen())), 15)
        self.assertEqual(len(make_dev.cube(4)), 32)
        for edges, n, degree in ((make_dev.k33(), 6, 3), (make_dev.petersen(), 10, 3), (make_dev.cube(4), 16, 4)):
            counts = [sum(1 for edge in edges if v in edge) for v in range(n)]
            self.assertEqual(counts, [degree] * n)
        # K3,3 and the four-dimensional cube are bipartite with too many edges to be planar.
        self.assertFalse(is_planar_by_edge_count(6, 9, bipartite=True))
        self.assertFalse(is_planar_by_edge_count(16, 32, bipartite=True))

    def test_every_coupling_is_realisable(self):
        for case in self.cases.values():
            if case["schema"].endswith("funnel-case/v1"):
                continue
            ceiling = 0.5 * math.log(1 + case["K2"] / 4)
            self.assertEqual(len(case["fields"]), case["n"], case["id"])
            for i, j, coupling in case["edges"]:
                self.assertTrue(0 <= i < j < case["n"], case["id"])
                self.assertLess(abs(coupling), ceiling, case["id"])

    def test_stochastic_cases_stay_small_and_weak(self):
        for case in self.cases.values():
            if case.get("stochastic"):
                self.assertLessEqual(case["n"], 6, case["id"])
                self.assertLessEqual(max(abs(c) for _, _, c in case["edges"]), 0.8, case["id"])

    def test_noise_cases_are_frustrated(self):
        """No assignment satisfies every edge, so the ground state has open sites."""
        for name in ("dev-triangle-frustrated", "dev-k33-noise", "dev-petersen-noise"):
            case = self.cases[name]
            best = min(
                sum(1 for i, j, c in case["edges"] if c * s[i] * s[j] < 0)
                for s in itertools.product((1, -1), repeat=case["n"])
            )
            self.assertGreater(best, 0, name)

    def test_funnel_priors_sum_to_one(self):
        for case in self.cases.values():
            if case["schema"].endswith("funnel-case/v1"):
                self.assertAlmostEqual(sum(k["prior"] for k in case["classes"]), 1.0, places=12, msg=case["id"])
                for k in case["classes"]:
                    self.assertEqual(k["matched"] + k["mismatched"] + k["open"], case["sites"], case["id"])

    def test_files_parse(self):
        for path in sorted((HERE / "dev").glob("*.json")):
            self.assertEqual(json.loads(path.read_text())["id"], path.stem)


if __name__ == "__main__":
    unittest.main()
