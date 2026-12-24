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
        instances = [c for c in self.cases.values() if c["schema"].endswith(".case/v2")]
        instances += [c["ising"] for c in self.cases.values() if c["schema"].endswith("readout-case/v1")]
        self.assertEqual(len(instances), 9)
        for case in instances:
            ceiling = make_dev.ceiling(case["K2"], case["crosstalk"], len(case["edges"]))
            self.assertLessEqual(ceiling, 0.5 * math.log(1 + case["K2"] / 4), case["id"])
            self.assertEqual(len(case["fields"]), case["n"], case["id"])
            for i, j, coupling in case["edges"]:
                self.assertTrue(0 <= i < j < case["n"], case["id"])
                self.assertLess(abs(coupling), ceiling, case["id"])

    def test_ceiling_falls_as_edges_are_added(self):
        values = [make_dev.ceiling(100.0, 0.001, edges) for edges in (9, 32, 128, 512)]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertAlmostEqual(values[0], 1.612, places=3)
        self.assertAlmostEqual(values[3], 0.980, places=3)

    def test_gated_shape_cases(self):
        """A field on every unit, one ground state, couplings in range, and a blank that loses 7 bits or more."""
        for name in ("dev-petersen-noise", "dev-cube4-noise"):
            case = self.cases[name]
            found = make_dev.summary(case)
            self.assertTrue(all(h != 0 for h in case["fields"]), name)
            self.assertEqual(len(found["ground_states"]), 1, name)
            self.assertGreaterEqual(found["blank_bits_lost"], 7.0, name)
            self.assertTrue(all(0.5 <= abs(c) <= 1.2 for _, _, c in case["edges"]), name)
            self.assertEqual(case["K2"], 100.0, name)
        self.assertLess(make_dev.summary(self.cases["dev-k33-noise"])["blank_bits_lost"], 7.0)

    def test_perturbations_follow_the_protocol(self):
        for case in self.cases.values():
            block = case.get("perturbation")
            if block:
                self.assertEqual(block["draws"], 2000 if case["n"] <= 10 else 500, case["id"])
                self.assertEqual(block["sigma_grid"], sorted(block["sigma_grid"]), case["id"])
                self.assertIn(block["energy_sigma_kcal"], block["sigma_grid"], case["id"])
                self.assertEqual(block["calibration_error_kcal"], [0.05, 0.1], case["id"])

    def test_readout_cases(self):
        readouts = [c for c in self.cases.values() if c["schema"].endswith("readout-case/v1")]
        self.assertEqual(len(readouts), 3)
        unsatisfied = {}
        for case in readouts:
            instance = case["ising"]
            self.assertIsNone(instance["perturbation"], case["id"])
            self.assertIn(case["operator"], case, case["id"])
            unsatisfied[case["id"]] = min(
                sum(1 for i, j, c in instance["edges"] if c * s[i] * s[j] < 0)
                for s in itertools.product((1, -1), repeat=instance["n"])
            )
        self.assertEqual(unsatisfied["dev-readout-ferromagnet-closure"], 0)
        self.assertGreater(unsatisfied["dev-readout-k33-closure"], 0)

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
