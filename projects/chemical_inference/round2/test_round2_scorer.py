import unittest

from projects.chemical_inference.full_ledger.test_scorer import example
from projects.chemical_inference.round2.round2_scorer import score_fidelity, score_gate_b, score_readout


def axis(chemical, gpu, *, unit, direction, deliverable_id="histogram"):
    return {"deliverable_id": deliverable_id, "definition": "matched RAM output at TV <= 0.05",
            "unit": unit, "direction": direction, "chemical": chemical, "gpu": gpu}


class FidelityTests(unittest.TestCase):
    def test_identical_distributions_have_zero_error(self):
        p = {"bin0": 0.25, "bin1": 0.75, "bin2": 0}
        result = score_fidelity(p, dict(reversed(list(p.items()))), max_tv=0, max_kl_nats=0)
        self.assertEqual(result["total_variation"], 0)
        self.assertEqual(result["kl_reference_to_observed_nats"], 0)
        self.assertTrue(result["meets_fidelity_arithmetic"])

    def test_kl_uses_reference_to_observed_direction(self):
        result = score_fidelity({"a": 1, "b": 0}, {"a": 0.5, "b": 0.5}, max_tv=0.5, max_kl_nats=0.7)
        self.assertAlmostEqual(result["kl_reference_to_observed_nats"], 0.6931471805599453)
        self.assertEqual(result["total_variation"], 0.5)
        self.assertTrue(result["meets_fidelity_arithmetic"])

    def test_missing_reference_support_is_explicit(self):
        result = score_fidelity({"a": 1, "b": 0}, {"a": 0, "b": 1}, max_tv=1, max_kl_nats=10)
        self.assertEqual(result["missing_reference_support"], ["a"])
        self.assertIsNone(result["kl_reference_to_observed_nats"])
        self.assertFalse(result["meets_fidelity_arithmetic"])

    def test_unmatched_or_invalid_mass_fails(self):
        for observed in ({"b": 1}, {"a": 0.9}, {"a": float("nan")}, {"a": True}):
            with self.subTest(observed=observed), self.assertRaises(ValueError):
                score_fidelity({"a": 1}, observed, max_tv=0.05, max_kl_nats=0.02)


class ReadoutTests(unittest.TestCase):
    def test_historical_read_break_even(self):
        result = score_readout(2.75e-7, 1.67e-9, 165)
        self.assertEqual(result["minimum_whole_deliverables_per_read"], 165)
        self.assertTrue(result["meets_read_budget_arithmetic"])
        self.assertFalse(score_readout(2.75e-7, 1.67e-9, 164)["meets_read_budget_arithmetic"])

    def test_zero_delivery_has_no_unit_cost(self):
        result = score_readout(1, 1, 0)
        self.assertIsNone(result["usd_per_deliverable"])
        self.assertFalse(result["meets_read_budget_arithmetic"])
        with self.assertRaises(ValueError):
            score_readout(1, 0, 1)


class GateBTests(unittest.TestCase):
    def test_exact_set_uses_canonical_accounting_and_any_axis(self):
        ledger = example()
        ledger["gpu"]["costs"]["C_cal"]["usd"] -= 1
        result = score_gate_b("toy", ledger=ledger)
        self.assertEqual(result["passing_units"], ["wall_plug_j"])
        self.assertTrue(result["meets_10x_any_unit"])
        self.assertFalse(result["meets_10x_dual_unit"])
        self.assertEqual(result["evidence_qualified_passing_axes"], [])

    def test_more_axes_work_with_a_matched_histogram(self):
        axes = {
            "latency": axis(0.1, 2, unit="s", direction="lower"),
            "throughput": axis(100, 10, unit="histograms/s", direction="higher"),
            "quality": axis(1, 1, unit="TV error", direction="lower"),
        }
        sources = {
            "latency": {"status": "measured", "source": "fixture", "unverified_inputs": ["chemistry timing"]},
            "throughput": {"status": "reported", "source": "fixture", "unverified_inputs": []},
        }
        result = score_gate_b("histogram", axes=axes, evidence=sources)
        self.assertEqual(result["passing_units"], ["throughput", "latency"])
        self.assertEqual(result["evidence_qualified_passing_axes"], ["throughput"])
        self.assertFalse(result["meets_10x_dual_unit"])

    def test_incompatible_axis_or_evidence_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "matched deliverable"):
            score_gate_b("histogram", axes={"latency": axis(1, 20, unit="s", direction="lower",
                                                            deliverable_id="full-state")})
        with self.assertRaisesRegex(ValueError, "direction"):
            score_gate_b("histogram", axes={"latency": axis(1, 20, unit="s", direction="higher")})
        with self.assertRaisesRegex(ValueError, "cannot override"):
            score_gate_b("toy", ledger=example(), axes={"usd": None})
        with self.assertRaisesRegex(ValueError, "compared axes"):
            score_gate_b("histogram", axes={"latency": axis(1, 20, unit="s", direction="lower")},
                         evidence={"quality": {}})


if __name__ == "__main__":
    unittest.main()
