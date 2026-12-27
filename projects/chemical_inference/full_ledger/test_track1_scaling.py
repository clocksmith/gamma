import math
import unittest

from . import scorer
from . import track1_scaling as model


class ScalingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.anchors = model.b5_anchors()

    def test_reproduces_frozen_b5_pool_ceiling(self):
        self.assertAlmostEqual(self.anchors[48].seconds, 0.017014215991366655)
        self.assertAlmostEqual(self.anchors[64].seconds, 0.04408448201138526)
        self.assertAlmostEqual(model.g3_read_ceiling(self.anchors[48].seconds), 1.890468443)
        self.assertAlmostEqual(model.g3_read_ceiling(self.anchors[64].seconds), 4.898275779)

    def test_b5_96_challenge_is_measured_but_80_and_128_are_projected(self):
        point = self.anchors[96]
        self.assertEqual(point.starts, 291)
        self.assertAlmostEqual(point.seconds, 0.2595, places=4)
        mid = model.b5_control(80, self.anchors)
        self.assertAlmostEqual(mid.seconds, math.sqrt(self.anchors[64].seconds * point.seconds))
        self.assertIn("interpolation", mid.evidence)
        self.assertIn("extrapolation", model.b5_control(128, self.anchors).evidence)

    def test_retry_applies_once_and_reads_include_rejected_candidates(self):
        costs, precision = model.chemical_attempt(64, 2, 1e-5, 8, 15, 1e-4, 900, 0.2, 100)
        probability = (1 - (1 - precision) ** 8) * 0.8
        result = costs.report()
        self.assertAlmostEqual(result["expected_unique_per_attempt"], probability)
        self.assertAlmostEqual(result["p_retry"], 1 - probability)
        self.assertEqual(result["candidates_checked"], 8)
        self.assertEqual(result["expected_unique_on_delivery"], 1)
        self.assertEqual(costs.silicon_check, model.check_cost(64, 8))
        self.assertAlmostEqual(result["usd_per_verified"], costs.total.usd / probability)
        self.assertAlmostEqual(result["joules_per_verified"], costs.total.joules / probability)

    def test_zero_yield_can_never_earn_a_verified_solution(self):
        costs, physics = model.binary_chemical(96, anneal_cap_s=0)
        self.assertEqual(physics["kinetic_completion"], 0)
        self.assertEqual(costs.report()["p_retry"], 1)
        self.assertIsNone(costs.report()["usd_per_verified"])
        self.assertGreater(costs.total.usd, 0)

    def test_read_depth_caps_routed_tasks_and_reuse_amortizes_fab_only(self):
        low, physics = model.binary_chemical(96, 10, reads=32, route_limit=model.READ_CAP)
        high, _ = model.binary_chemical(96, 25, reads=32, route_limit=model.READ_CAP)
        self.assertEqual(physics["routed_tasks"], model.READ_CAP // 32)
        self.assertAlmostEqual(low.total.usd - high.total.usd, low.fab_prep.usd * 0.06)
        self.assertAlmostEqual(low.total.joules - high.total.joules, low.fab_prep.joules * 0.06)
        self.assertEqual(low.output, high.output)
        with self.assertRaises(ValueError):
            model.chemical_attempt(64, 2, 0.5, 32, 15, 1e-5, 900, 0.05,
                                   model.READ_CAP // 32 + 1)

    def test_disorder_leakage_and_kinetic_wall_at_large_n(self):
        benign, plain = model.binary_chemical(128, leakage=1e-6, dosing_cv=0.02)
        stressed, damaged = model.binary_chemical(128, leakage=1e-4)
        _, at_64 = model.binary_chemical(64)
        self.assertEqual(damaged["anneal_seconds"], 900)
        self.assertAlmostEqual(damaged["dosing_relative_variance"], 0.02)
        self.assertGreater(at_64["kinetic_completion"], damaged["kinetic_completion"])
        self.assertGreater(plain["disorder_factor"], damaged["disorder_factor"])
        self.assertGreater(benign.output, stressed.output)

    def test_hit_probability_stable_in_rare_and_degenerate_cases(self):
        self.assertEqual(model.hit_probability(1, 0), 0)
        self.assertEqual(model.hit_probability(0, 100), 0)
        self.assertEqual(model.hit_probability(1, 2), 1)
        self.assertAlmostEqual(model.hit_probability(1e-20, 10) / 1e-19, 1)

    def test_every_scaling_payload_agrees_with_the_canonical_scorer(self):
        report = model.audit(sweep=True, cap_sweep=True)
        self.assertEqual(len(report["sweep"]), 90)
        self.assertEqual(len(report["capacity_sweep"]), 24)
        for rows in report.values():
            for row in rows:
                with self.subTest(n=row["n"], physics=row["physics"]):
                    scored = scorer.score_comparison(row["canonical_payload"])
                    for a, b in zip(scored["gpu_over_chemical"].values(),
                                    row["chemical_advantage_vs_gpu"].values()):
                        self.assertTrue(math.isclose(a, b, rel_tol=1e-10))


if __name__ == "__main__":
    unittest.main()
