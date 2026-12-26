"""Checks on Model F and claims F1 to F4. Standard library only."""
from __future__ import annotations

import copy
import importlib.util
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV = HERE.parent / "cases" / "dev"
sys.path.insert(0, str(HERE))

import model_f  # noqa: E402
import run  # noqa: E402
import stats  # noqa: E402


def load(name: str) -> dict:
    return json.loads((DEV / f"{name}.json").read_text())


def funnel_cases() -> list[dict]:
    cases = [json.loads(path.read_text()) for path in sorted(DEV.glob("*.json"))]
    return [case for case in cases if case["schema"] == run.FUNNEL_CASE]


def reference():
    """The closed forms the ledger uses, loaded only here, to compare against."""
    spec = importlib.util.spec_from_file_location("ledger_funnel", HERE.parent / "ledger" / "funnel.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def closure_case(exposure, discrimination, leak, sites, digestions=1, challenges=1, recovery=1.0, open_d=None) -> dict:
    return {"operator": "closure", "sites": sites, "passes": {"digestions": digestions, "rechallenges": challenges},
            "closure": {"seal_exposure": exposure, "discrimination": discrimination, "open_discrimination": open_d, "circle_recovery": recovery, "linear_leak": leak}}


def sites(matched, mismatched=0, open_sites=0) -> dict:
    return {"matched": matched, "mismatched": mismatched, "open": open_sites}


class ClosedForms(unittest.TestCase):
    def test_agree_with_the_ledger(self):
        funnel = reference()
        for case in funnel_cases():
            passes = case["passes"]
            for k in case["classes"]:
                if case["operator"] == "closure":
                    setting = dict(case["closure"])
                    if setting["open_discrimination"] is None:
                        setting["open_discrimination"] = math.inf
                    once = funnel.Closure(**setting).survival(k["matched"], k["mismatched"], k["open"], passes["digestions"])
                else:
                    once = funnel.depletion_survival(k["mismatched"] + k["open"], **case["depletion"])
                self.assertAlmostEqual(model_f.survival(case, k) / once ** passes["rechallenges"], 1.0, places=12, msg=case["id"])

    def test_simulation_agrees_on_every_development_case(self):
        for case in funnel_cases():
            case["molecules"] = 100000
            for row in model_f.run(case)["classes"]:
                self.assertGreater(row["binomial_tail"], 1e-6, (case["id"], row["name"]))

    def test_every_pass_is_simulated(self):
        """Soft numbers, so survivors are common and each pass leaves a clear mark."""
        case = load("dev-closure-soft")
        case["molecules"] = 100000
        seen = []
        for digestions, challenges in ((1, 1), (3, 1), (1, 2), (2, 2)):
            case["passes"] = {"digestions": digestions, "rechallenges": challenges}
            rows = model_f.run(case)["classes"]
            seen.append(rows[0]["survivors"])
            for row in rows:
                self.assertGreater(row["binomial_tail"], 1e-6, (digestions, challenges, row["name"]))
        self.assertEqual(len(set(seen)), 4)
        case = load("dev-depletion-frustrated-target")
        case["molecules"], case["passes"]["rechallenges"], case["depletion"]["base_recovery"] = 100000, 2, 0.8
        for row in model_f.run(case)["classes"]:
            self.assertGreater(row["binomial_tail"], 1e-6, row["name"])

    def test_the_route_that_ignores_the_sites(self):
        case = load("dev-closure-soft")
        case["molecules"], case["closure"]["closed_anyway"], case["passes"]["rechallenges"] = 100000, 0.3, 2
        for row in model_f.run(case)["classes"]:
            self.assertGreater(row["binomial_tail"], 1e-6, row["name"])
        wrong_route = load("dev-closure-8-wrong-route")
        self.assertAlmostEqual(model_f.survival(wrong_route, wrong_route["classes"][2]), 1e-6 + (1 - 1e-6) * 1e-5, places=18)

    def test_the_comparison_can_fail(self):
        """A discrimination of 6 in place of 5 moves the one-mismatch survivors by about seven standard errors here."""
        case = load("dev-closure-soft")
        case["molecules"] = 200000
        wrong = copy.deepcopy(case)
        wrong["closure"]["discrimination"] = 6
        survivors = model_f.simulate(wrong, case["classes"][1], random.Random(1))
        self.assertLess(stats.binomial_tail(survivors, 200000, model_f.survival(case, case["classes"][1])), 1e-6)

    def test_undefined_cases_are_refused(self):
        case = load("dev-depletion-frustrated-target")
        case["passes"]["digestions"] = 2
        with self.assertRaises(ValueError):
            model_f.run(case)
        case = load("dev-closure-8")
        case["classes"][0]["matched"] = 7
        with self.assertRaises(ValueError):
            model_f.run(case)


class BinomialTail(unittest.TestCase):
    def test_against_direct_sums(self):
        for trials, p in ((20, 0.3), (50, 0.02), (7, 0.5)):
            pmf = [math.comb(trials, k) * p ** k * (1 - p) ** (trials - k) for k in range(trials + 1)]
            for k in range(trials + 1):
                direct = min(1.0, 2 * min(math.fsum(pmf[:k + 1]), math.fsum(pmf[k:])))
                self.assertAlmostEqual(stats.binomial_tail(k, trials, p), direct, places=11)

    def test_rare_and_certain(self):
        self.assertAlmostEqual(stats.binomial_tail(1, 10 ** 6, 1e-12) / 2e-6, 1.0, places=5)
        self.assertEqual(stats.binomial_tail(0, 10, 0.0), 1.0)
        self.assertEqual(stats.binomial_tail(1, 10, 0.0), 0.0)
        self.assertEqual(stats.binomial_tail(10, 10, 1.0), 1.0)


class Claims(unittest.TestCase):
    """The proofs are in sim/README.md. These look for counterexamples."""

    def test_f1_one_challenge_is_bounded_by_the_discrimination(self):
        rng = random.Random(31)
        closest = 0.0
        for _ in range(20000):
            d, n = 10 ** rng.uniform(0, 7), rng.randint(1, 60)
            leak, recovery = 10 ** rng.uniform(-12, 0), rng.uniform(0.01, 1.0)
            case = closure_case(10 ** rng.uniform(-4, 2), d, leak, n, rng.randint(1, 3), 1, recovery)
            enrichment = model_f.survival(case, sites(n)) / model_f.survival(case, sites(n - 1, 1))
            self.assertLessEqual(enrichment, max(1.0, d) * (1 + 1e-9))
            closest = max(closest, enrichment / d)
        self.assertGreater(closest, 0.95)  # the bound is approached, at vanishing yield

    def test_f1_with_a_route_that_ignores_the_sites(self):
        """The cap is the target's survival over (c^digestions * closed_anyway)^rechallenges. Without the powers it can be broken."""
        rng, broken = random.Random(32), 0
        for _ in range(5000):
            case = closure_case(10 ** rng.uniform(-2, 1), 10 ** rng.uniform(0, 7), 0.0, 6, rng.randint(1, 3), rng.randint(1, 3), rng.uniform(0.1, 1.0))
            case["closure"]["closed_anyway"] = 10 ** rng.uniform(-6, -0.1)
            anyway, recovery = case["closure"]["closed_anyway"], case["closure"]["circle_recovery"]
            target = model_f.survival(case, sites(6))
            enrichment = target / model_f.survival(case, sites(5, 1))
            challenges = case["passes"]["rechallenges"]
            self.assertLessEqual(enrichment, case["closure"]["discrimination"] ** challenges * (1 + 1e-9))
            self.assertLessEqual(enrichment, target / (recovery ** case["passes"]["digestions"] * anyway) ** challenges * (1 + 1e-9))
            broken += enrichment > target / (recovery * anyway) * (1 + 1e-9)
        self.assertGreater(broken, 0)

    def test_f1_fails_across_challenges(self):
        case = closure_case(0.5, 10.0, 0.0, 1, challenges=2)
        enrichment = model_f.survival(case, sites(1)) / model_f.survival(case, sites(0, 1))
        self.assertGreater(enrichment, 10.0)
        self.assertLess(enrichment, 100.0)

    def test_f2_open_targets(self):
        shut = closure_case(1.7, 1e4, 1e-3, 8)
        target = model_f.survival(shut, sites(7, 0, 1))
        self.assertEqual(target, 1e-3)
        self.assertEqual(target / model_f.survival(shut, sites(5, 1, 2)), 1.0)
        self.assertLess(target / model_f.survival(shut, sites(7, 1)), 1.0)  # a decoy without an open site does better
        finite = closure_case(1.2, 5.0, 0.05, 6, open_d=40.0)
        self.assertGreater(model_f.survival(finite, sites(5, 0, 1)) / model_f.survival(finite, sites(4, 0, 2)), 1.0)

    def test_f3_more_digestions_stop_at_the_sealing_ratio(self):
        q = model_f.seal_probabilities(closure_case(1.7, 1e4, 0, 8)["closure"])
        limit = q["matched"] / q["mismatched"]
        last = 0.0
        for digestions in range(1, 8):
            case = closure_case(1.7, 1e4, 1e-3, 8, digestions, recovery=0.9)
            now = model_f.survival(case, sites(8)) / model_f.survival(case, sites(7, 1))
            self.assertGreaterEqual(now, last * (1 - 1e-12))
            last = now
        self.assertAlmostEqual(last / limit, 1.0, places=9)

    def test_f4_exposed_targets_pay_for_every_site(self):
        case = {"operator": "depletion", "sites": 32, "passes": {"digestions": 1, "rechallenges": 1}, "depletion": {"per_site_survival": 0.25, "base_recovery": 0.7}}
        self.assertAlmostEqual(model_f.survival(case, sites(28, 1, 3)), 0.7 * 4.0 ** -4, places=15)


class CommandLine(unittest.TestCase):
    def test_funnel_result(self):
        with tempfile.TemporaryDirectory() as folder:
            case = load("dev-closure-soft")
            case["molecules"] = 2000
            source, out = Path(folder) / "case.json", Path(folder) / "out.json"
            source.write_text(json.dumps(case))
            self.assertEqual(run.main(["funnel", str(source), str(out)]), 0)
            result = json.loads(out.read_text())
        self.assertEqual([row["name"] for row in result["classes"]], ["target", "one-mismatch", "mismatch-and-open"])
        self.assertAlmostEqual(result["odds_enrichment"], 2.2608421981776, places=10)


if __name__ == "__main__":
    unittest.main()
