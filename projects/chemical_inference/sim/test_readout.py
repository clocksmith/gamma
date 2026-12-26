"""Checks on the readout of a Model A instance (claim F5). Standard library only."""
from __future__ import annotations

import itertools
import json
import math
import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV = HERE.parent / "cases" / "dev"
sys.path.insert(0, str(HERE))

import model_a  # noqa: E402
import model_f  # noqa: E402
import readout  # noqa: E402


def load(name: str) -> dict:
    return json.loads((DEV / f"{name}.json").read_text())


class Readout(unittest.TestCase):
    def test_matched_law_by_listing_patterns(self):
        chances = [0.1, 0.7, 0.0, 1.0, 0.45]
        direct = [0.0] * 6
        for pattern in itertools.product((0, 1), repeat=5):
            direct[sum(pattern)] += math.prod(p if m else 1 - p for p, m in zip(chances, pattern))
        for a, b in zip(readout.matched_law(chances), direct, strict=True):
            self.assertAlmostEqual(a, b, places=15)

    def test_snapshot_by_direct_simulation(self):
        """Draw states from p_A, bridges at that instant, then two challenges on the inherited pattern."""
        case = load("dev-readout-k33-closure")
        case["closure"] = {"seal_exposure": 2.5, "discrimination": 5, "open_discrimination": 4, "circle_recovery": 0.9, "linear_leak": 0.1}
        case["passes"]["rechallenges"] = 2
        case["ising"]["crosstalk"] = 0.002
        out = readout.run(case)["snapshot"]
        system = model_a.compile_case(case["ising"])
        p = model_a.normalise(model_a.log_weights(system))
        rng, molecules, kept, ground_kept = random.Random(3), 60000, 0, 0
        ground = set(model_a.ground_states(model_a.target_logs(case["ising"])))
        once = dict(case, passes={"digestions": 1, "rechallenges": 1})
        table = [model_f.survival(once, {"matched": m, "mismatched": 0, "open": 9 - m}) for m in range(10)]
        for s in rng.choices(range(64), weights=p, k=molecules):
            matched = sum(rng.random() < e.bridge[2 * (s >> e.i & 1) + (s >> e.j & 1)] / e.z(s >> e.i & 1, s >> e.j & 1) for e in system.edges)
            if rng.random() < table[matched] and rng.random() < table[matched]:
                kept += 1
                ground_kept += s in ground
        want = out["p_ground"] * out["ground_survival"]
        self.assertLess(abs(ground_kept / molecules - want), 4.5 * math.sqrt(want / molecules))
        share = out["ground_share_after"]
        self.assertLess(abs(ground_kept / kept - share), 4.5 * math.sqrt(share * (1 - share) / kept))

    def test_bridge_chance_with_ideal_doses(self):
        """A satisfied edge is bridged 1 - exp(-2|J|) of the time, an unsatisfied one never."""
        case = load("dev-readout-k33-closure")["ising"]
        for e, (_, _, c) in zip(model_a.compile_case(case).edges, case["edges"]):
            good, bad = ((1, 1), (1, 0)) if c > 0 else ((1, 0), (1, 1))
            self.assertAlmostEqual(e.bridge[2 * good[0] + good[1]] / e.z(*good), 1 - math.exp(-2 * abs(c)), places=14)
            self.assertEqual(e.bridge[2 * bad[0] + bad[1]], 0.0)

    def test_closure_cannot_select_on_a_frustrated_instance(self):
        """Every state has an open site, so all survive at the leak and the share does not move."""
        for variant in readout.run(load("dev-readout-k33-closure")).values():
            self.assertAlmostEqual(variant["ground_share_after"] / variant["p_ground"], 1.0, places=12)
            self.assertAlmostEqual(variant["ground_survival"] / 1e-6, 1.0, places=12)

    def test_both_conditions_are_needed(self):
        case = load("dev-readout-k33-closure")
        for changes, found in (({}, [True, True]), ({"reads": [10, 1e6]}, [False, True]), ({"replicas": 1e6}, [False, False])):
            self.assertEqual([r["found"] for r in readout.run(dict(case, **changes))["snapshot"]["reads"]], found)


if __name__ == "__main__":
    unittest.main()
