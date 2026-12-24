#!/usr/bin/env python3
"""Checks for the gate scorer. The seat results here are synthetic: they test the scorer, not the models."""
from __future__ import annotations

import copy
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "cases"))
import make_dev  # noqa: E402
import score  # noqa: E402

DEV = HERE.parent / "cases" / "dev"
LEDGER = HERE.parent / "ledger" / "ledger.json"
CHAIN = {"states": 40, "transitions": 164, "unpaired": 0, "detailed_balance_residual": 2e-16, "communicating_classes": 1, "marginal_max_error": 1e-16}
GRID = make_dev.SIGMA_GRID


def load(name: str) -> dict:
    return json.loads((DEV / f"{name}.json").read_text())


def sample_counts(law: list[float], samples: int, seed: int) -> list[int]:
    rng = random.Random(seed)
    counts = [0] * len(law)
    for k in rng.choices(range(len(law)), weights=law, k=samples):
        counts[k] += 1
    return counts


def ising_result(case: dict, seed: int = 7) -> dict:
    law = score.target_law(case)
    found = make_dev.summary(case)      # written separately from the scorer's own arithmetic
    out = {"exact_marginal": law, "ground_states": found["ground_states"], "gap": found["gap"], "blank_bits_lost": found["blank_bits_lost"],
           "coupling_ceiling": make_dev.ceiling(case["K2"], case["crosstalk"], len(case["edges"])),
           "effective_J": [c for _, _, c in case["edges"]], "effective_h": list(case["fields"])}
    if len(case["edges"]) <= 3:
        out["chain"] = dict(CHAIN)
    if case.get("stochastic"):
        samples = case["stochastic"]["samples"]
        out["stochastic"] = {"samples": samples, "state_counts": sample_counts(law, samples, seed), "tau_time": 2.0, "sample_spacing_time": 6.0}
    return out


def deceptive_petersen() -> tuple[dict, dict]:
    """A gated-shaped Petersen case whose fields point at a local minimum that is not the ground state, and its honest twin."""
    template = load("dev-petersen-noise")
    for seed in range(1, 400):
        edges = make_dev.couplings(make_dev.petersen(), seed, 0.5, 1.2)
        bare = dict(template, edges=edges, fields=[0.0] * 10)
        logs = make_dev.log_weights(bare)
        top = max(logs)
        minima = [k for k, v in enumerate(logs) if v < top - 0.5 and all(logs[k ^ (1 << i)] < v - 0.3 for i in range(10))]
        for state in sorted(minima, key=lambda k: -logs[k]):
            fields = [0.05 if state >> i & 1 else -0.05 for i in range(10)]
            case = dict(template, id="synthetic-deceptive", edges=edges, fields=fields)
            law = score.target_law(case)
            ground = score.ground_states(law)
            if len(ground) != 1 or not score.is_deceptive(case, law):
                continue
            honest = dict(case, id="synthetic-honest", fields=[0.05 if ground[0] >> i & 1 else -0.05 for i in range(10)])
            if score.is_gated(honest, score.target_law(honest)):
                return case, honest
    raise AssertionError("no deceptive Petersen case found")


def funnel_result(case: dict) -> dict:
    reference = score.funnel_reference(case)
    classes = [{"name": name, "survival_exact": value, "molecules": case["molecules"], "survivors": round(case["molecules"] * value)}
               for name, value in reference["survival"].items()]
    return {"classes": classes, "odds_enrichment": reference["odds_enrichment"]}


def perturbed_block(draws: int, grid: list[float], tv: float, bits: float) -> dict:
    def dosing(scale: float) -> dict:
        return {"tv": [tv * scale] * draws, "bits_lost": [bits * scale] * draws, "mode_in_ground_states": [True] * draws}
    steps = [s / 0.05 for s in grid]
    tolerance = {"sigma": grid, "median_tv": [0.02 * k for k in steps], "p95_tv": [0.04 * k for k in steps],
                 "median_bits_lost": [0.2 * k for k in steps], "p95_bits_lost": [0.8 * k for k in steps], "mode_share": [1.0] * len(grid)}
    tolerance["sampling_tolerance"] = score.largest_passing(grid, tolerance["median_tv"], tolerance["p95_tv"], score.SAMPLING_LIMITS)
    tolerance["search_tolerance"] = score.largest_passing(grid, tolerance["median_bits_lost"], tolerance["p95_bits_lost"], score.SEARCH_LIMITS)
    missed = [0] * draws
    return {"uncalibrated": dosing(1.0), "calibrated": dosing(0.01),
            "calibrated_with_error": {"0.05": dict(dosing(0.2), couplings_out_of_reach=missed), "0.1": dict(dosing(0.4), couplings_out_of_reach=missed)},
            "couplings_out_of_reach": missed, "tolerance": tolerance}


class Numerics(unittest.TestCase):
    def test_chi_square_tail_matches_closed_forms(self):
        self.assertAlmostEqual(score.chi_square_p(2.0, 2), math.exp(-1.0), places=12)       # series branch
        self.assertAlmostEqual(score.chi_square_p(10.0, 2), math.exp(-5.0), places=12)      # continued fraction
        self.assertAlmostEqual(score.chi_square_p(6.0, 4), math.exp(-3.0) * 4.0, places=12)
        self.assertAlmostEqual(score.chi_square_p(3.841458820694124, 1), 0.05, places=9)

    def test_binomial_tail(self):
        self.assertEqual(score.binomial_two_sided(5, 10, 0.5), 1.0)
        self.assertAlmostEqual(score.binomial_two_sided(0, 10, 0.5), 2 / 1024, places=15)
        self.assertGreater(score.binomial_two_sided(1010, 1000000, 1e-3), 0.5)
        self.assertLess(score.binomial_two_sided(1200, 1000000, 1e-3), 1e-6)
        self.assertLess(score.binomial_two_sided(820, 1000000, 1e-3), 1e-6)

    def test_quantile_is_nearest_rank(self):
        values = list(range(10, 0, -1))
        self.assertEqual(score.quantile(values, 0.5), 5)
        self.assertEqual(score.quantile(values, 0.95), 10)
        self.assertEqual(score.quantile([3.0], 0.95), 3.0)

    def test_tolerance_stops_at_the_first_failure(self):
        grid = [0.05, 0.1, 0.15, 0.2]
        self.assertEqual(score.largest_passing(grid, [0.1, 0.2, 2.0, 0.1], [1, 1, 1, 1], score.SEARCH_LIMITS), 0.1)
        self.assertEqual(score.largest_passing(grid, [2.0, 0.1, 0.1, 0.1], [1, 1, 1, 1], score.SEARCH_LIMITS), 0.0)
        self.assertEqual(score.largest_passing(grid, [0.1] * 4, [3.3] * 4, score.SEARCH_LIMITS), 0.2)


class ModelA(unittest.TestCase):
    def setUp(self):
        self.alpha = score.FAMILY_ALPHA / 3

    def test_agreeing_seats_pass(self):
        for name in ("dev-edge", "dev-triangle-frustrated", "dev-k33"):
            case = load(name)
            found = score.score_ising(case, ising_result(case, seed=1), ising_result(case, seed=2), self.alpha)
            self.assertEqual(found["problems"], [], name)
            self.assertTrue(found["control_couplings_times_1.2_rejected"], name)

    def test_field_control_runs_only_with_a_field(self):
        edge, triangle = load("dev-edge"), load("dev-triangle-frustrated")
        self.assertIn("control_field_signs_flipped_rejected", score.score_ising(edge, ising_result(edge), ising_result(edge), self.alpha))
        self.assertNotIn("control_field_signs_flipped_rejected", score.score_ising(triangle, ising_result(triangle), ising_result(triangle), self.alpha))

    def test_a_wrong_marginal_fails(self):
        case = load("dev-edge")
        wrong = ising_result(case)
        wrong["exact_marginal"] = [p + d for p, d in zip(wrong["exact_marginal"], (1e-9, -1e-9, 0.0, 0.0))]
        found = score.score_ising(case, wrong, ising_result(case), self.alpha)
        self.assertTrue(any("differ" in p for p in found["problems"]))
        self.assertTrue(any("from the target" in p for p in found["problems"]))

    def test_a_simulator_with_wrong_couplings_fails(self):
        case = load("dev-k33")
        builder = ising_result(case)
        builder["stochastic"]["state_counts"] = sample_counts(score.target_law(case, coupling_scale=1.2), case["stochastic"]["samples"], 3)
        found = score.score_ising(case, builder, ising_result(case), self.alpha)
        self.assertTrue(any("does not match" in p for p in found["problems"]))

    def test_a_test_without_power_is_reported(self):
        case = load("dev-k33")
        builder = ising_result(case)
        builder["stochastic"]["state_counts"] = sample_counts(score.target_law(case), 60, 4)
        found = score.score_ising(case, builder, ising_result(case), self.alpha)
        self.assertTrue(any("no power" in p for p in found["problems"]))

    def test_summary_values_are_checked_three_ways(self):
        case = load("dev-k33")
        builder, oracle = ising_result(case), ising_result(case)
        builder["gap"] += 1e-6
        oracle["effective_J"][2] *= 1.001
        builder["stochastic"]["sample_spacing_time"] = 5.0
        builder["stochastic"]["state_counts"][0] += 1
        problems = score.score_ising(case, builder, oracle, self.alpha)["problems"]
        for words in ("builder gap", "seats differ on effective_J", "under 3 times tau", "state_counts add up"):
            self.assertTrue(any(words in p for p in problems), words)
        self.assertEqual(len(problems), 4)

    def test_a_bad_chain_fails(self):
        case = load("dev-edge")
        builder = ising_result(case)
        builder["chain"]["unpaired"] = 2
        oracle = ising_result(case)
        oracle["chain"]["states"] = 41
        problems = score.score_ising(case, builder, oracle, self.alpha)["problems"]
        self.assertTrue(any("chains differ in states" in p for p in problems))
        self.assertTrue(any("builder chain" in p for p in problems))

    def test_perturbed_values_are_compared_draw_by_draw(self):
        case = load("dev-petersen-noise")
        block = case["perturbation"]
        seats = [dict(ising_result(case), perturbed=perturbed_block(block["draws"], block["sigma_grid"], 0.3, 1.0)) for _ in range(2)]
        found = score.score_ising(case, seats[0], seats[1], self.alpha)
        self.assertEqual(found["problems"], [])
        self.assertTrue(found["gated"])
        self.assertEqual(found["sampling_tolerance"], 0.1)
        self.assertEqual(found["search_tolerance"], 0.2)
        self.assertAlmostEqual(found["dosing"]["calibrated_with_error 0.1"]["p95_bits_lost"], 0.4)
        moved = copy.deepcopy(seats[0])
        moved["perturbed"]["calibrated"]["bits_lost"][17] += 1e-6
        moved["perturbed"]["tolerance"]["search_tolerance"] = 0.4
        moved["perturbed"]["calibrated_with_error"]["0.1"]["couplings_out_of_reach"][3] = 1
        problems = score.score_ising(case, moved, seats[1], self.alpha)["problems"]
        self.assertTrue(any("calibrated_with_error 0.1: seats differ on couplings_out_of_reach" in p for p in problems))
        self.assertTrue(any(p.startswith("calibrated bits_lost") for p in problems))
        self.assertTrue(any("builder search_tolerance" in p for p in problems))

    def test_small_cases_are_not_gated(self):
        case = load("dev-k33-noise")
        block = case["perturbation"]
        seats = [dict(ising_result(case), perturbed=perturbed_block(block["draws"], block["sigma_grid"], 0.3, 1.0)) for _ in range(2)]
        self.assertFalse(score.score_ising(case, seats[0], seats[1], self.alpha)["gated"])

    def test_downhill_test_on_a_hand_checked_ring(self):
        # Four spins in a ferromagnetic ring. Fields point three up and one down, and the all-down state is the ground state.
        # The only downhill flip from the field-aligned state leads to all-up, which is a local minimum and not the ground state.
        ring = {"n": 4, "edges": [[0, 1, 1.0], [1, 2, 1.0], [2, 3, 1.0], [0, 3, 1.0]], "fields": [0.1, 0.1, 0.1, -0.35]}
        law = score.target_law(ring)
        self.assertEqual(score.ground_states(law), [0])
        self.assertTrue(score.is_deceptive(ring, law))
        aligned = dict(ring, fields=[-0.1, -0.1, -0.1, -0.35])
        self.assertFalse(score.is_deceptive(aligned, score.target_law(aligned)))
        no_field = dict(ring, fields=[0.1, 0.0, 0.1, -0.35])
        self.assertFalse(score.is_deceptive(no_field, score.target_law(no_field)), "a zero field means the case is not deceptive by definition")

    def test_a_deceptive_case_is_reported_and_never_gated(self):
        case, honest = deceptive_petersen()
        block = case["perturbation"]
        for candidate, deceptive in ((case, True), (honest, False)):
            law = score.target_law(candidate)
            self.assertEqual(score.is_deceptive(candidate, law), deceptive)
            seats = [dict(ising_result(candidate), perturbed=perturbed_block(block["draws"], block["sigma_grid"], 0.3, 1.0)) for _ in range(2)]
            found = score.score_ising(candidate, seats[0], seats[1], self.alpha)
            self.assertEqual(found["problems"], [])
            self.assertEqual(found["deceptive"], deceptive)
            self.assertEqual(found["gated"], not deceptive)
        noise = score.noise_gate({"d": {"gated": False, "deceptive": True, "sampling_tolerance": 0.0, "search_tolerance": 0.01},
                                  "g": {"gated": True, "deceptive": False, "sampling_tolerance": 0.02, "search_tolerance": 0.15}}, json.loads(LEDGER.read_text()))
        self.assertEqual(noise["gated_cases"], ["g"])
        self.assertEqual(noise["deceptive_cases"], ["d"])
        self.assertEqual(noise["search"]["worst_tolerance_kcal"], 0.15, "a deceptive case cannot set the worst tolerance")


class ModelF(unittest.TestCase):
    def test_reference_follows_the_protocol(self):
        case = load("dev-closure-8-wrong-route")
        reference = score.funnel_reference(case)
        self.assertLessEqual(reference["survival"]["target"] / reference["survival"]["one-mismatch"], case["closure"]["discrimination"])
        depletion = load("dev-depletion-frustrated-target")
        self.assertAlmostEqual(score.funnel_reference(depletion)["survival"]["five-exposed"], 0.5 ** 5, places=15)

    def test_agreeing_seats_pass_on_every_development_case(self):
        tested = 0
        for path in sorted(DEV.glob("*.json")):
            case = json.loads(path.read_text())
            if case["schema"].endswith("funnel-case/v1"):
                found = score.score_funnel(case, funnel_result(case), funnel_result(case))
                self.assertEqual(found["problems"], [], case["id"])
                tested += found["simulated_classes_tested"]
        self.assertGreater(tested, 5)

    def test_wrong_values_fail(self):
        case = load("dev-closure-8")
        wrong = funnel_result(case)
        wrong["classes"][1]["survival_exact"] *= 1 + 1e-6
        wrong["odds_enrichment"] *= 2
        problems = score.score_funnel(case, funnel_result(case), wrong)["problems"]
        self.assertEqual(len(problems), 2)
        off = funnel_result(case)
        off["classes"][0]["survivors"] = int(off["classes"][0]["survivors"] * 1.02)
        self.assertTrue(any("simulation of target" in p for p in score.score_funnel(case, off, funnel_result(case))["problems"]))

    def test_no_surviving_decoy_means_a_null_enrichment(self):
        case = load("dev-closure-8")
        case["closure"]["linear_leak"] = 0.0
        case["classes"] = [k for k in case["classes"] if k["name"] != "one-mismatch"]
        result = funnel_result(case)
        self.assertTrue(math.isinf(result["odds_enrichment"]))
        self.assertTrue(any("odds enrichment" in p for p in score.score_funnel(case, result, result)["problems"]))
        result["odds_enrichment"] = None
        self.assertEqual(score.score_funnel(case, result, result)["problems"], [])

    def test_readout_differences_fail(self):
        case = load("dev-readout-k33-depletion")
        variant = {"p_ground": 0.14, "ground_survival": 0.03, "ground_share_after": 0.4, "expected_ground_survivors": 4e9,
                   "reads": [{"reads": r, "expected_ground_reads": 0.4 * r, "found": True} for r in case["reads"]]}
        seat = {"snapshot": variant, "ideal_quench": copy.deepcopy(variant)}
        self.assertEqual(score.score_readout(case, seat, copy.deepcopy(seat))["problems"], [])
        other = copy.deepcopy(seat)
        other["snapshot"]["ground_share_after"] = 0.41
        other["ideal_quench"]["reads"][1]["found"] = False
        self.assertEqual(len(score.score_readout(case, seat, other)["problems"]), 2)


class Gates(unittest.TestCase):
    def test_noise_gate_can_fail_but_never_passes(self):
        ledger = json.loads(LEDGER.read_text())
        weak = {"a": {"gated": True, "sampling_tolerance": 0.0, "search_tolerance": 0.15}, "b": {"gated": True, "sampling_tolerance": 0.05, "search_tolerance": 0.3},
                "c": {"gated": False, "sampling_tolerance": 0.0, "search_tolerance": 0.0}}
        found = score.noise_gate(weak, ledger)
        self.assertEqual(found["gated_cases"], ["a", "b"])
        self.assertEqual(found["search"], {"outcome": "fails uncalibrated", "worst_tolerance_kcal": 0.15, "worst_case": "a"})
        self.assertEqual(found["sampling"]["outcome"], "fails uncalibrated")
        strong = {"a": {"gated": True, "sampling_tolerance": 0.25, "search_tolerance": 0.4}}
        self.assertEqual(score.noise_gate(strong, ledger)["search"]["outcome"], "not failed")
        unsourced = copy.deepcopy(ledger)
        unsourced["binding_energy_knowledge"]["inputs"] = {"x": "assumed"}
        self.assertEqual(score.noise_gate(strong, unsourced)["search"]["outcome"], "measure first")
        self.assertEqual(score.noise_gate({}, ledger)["search"]["outcome"], "INCOMPLETE")

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("cases", "builder", "oracle"):
                (root / name).mkdir()
            for name in ("dev-edge", "dev-closure-8"):
                case = load(name)
                (root / "cases" / f"{name}.json").write_text(json.dumps(case))
                result = ising_result(case) if name == "dev-edge" else funnel_result(case)
                for seat in ("builder", "oracle"):
                    (root / seat / f"{name}.json").write_text(json.dumps(result))
            found = score.score(root / "cases", root / "builder", root / "oracle", LEDGER)
            self.assertEqual((found["gates"]["G1"], found["gates"]["G2"]), ("PASS", "PASS"))
            self.assertIn("G1, exactness:** PASS", score.render(found))
            (root / "oracle" / "dev-closure-8.json").unlink()
            self.assertEqual(score.score(root / "cases", root / "builder", root / "oracle", LEDGER)["gates"]["G2"], "INCOMPLETE")
            (root / "oracle" / "dev-closure-8.json").write_text(json.dumps({"classes": []}))
            self.assertEqual(score.score(root / "cases", root / "builder", root / "oracle", LEDGER)["gates"]["G2"], "FAIL")


if __name__ == "__main__":
    unittest.main()
