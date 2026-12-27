"""Deterministic tests for the frozen full-cost comparison."""
import copy
import unittest

from projects.chemical_inference.full_ledger.scorer import COST_TERMS, SCHEMA, score_comparison, score_replay


def example():
    costs = {
        term: {"usd": n, "wall_plug_j": 2 * n}
        for n, term in enumerate(COST_TERMS, 1)
    }
    chemical = {
        "B_reuse": 2,
        "M_cand": 5,
        "p_retry": 0.5,
        "ram_output_ids": ["b", "a"],
        "costs": costs,
    }
    gpu = copy.deepcopy(chemical)
    for cost in gpu["costs"].values():
        for unit in cost:
            cost[unit] *= 10
    return {
        "schema": SCHEMA,
        "contract": {
            "instance_id": "toy",
            "verifier_id": "toy-verifier/v1",
            "output_encoding": "toy-canonical/v1",
            "target_ids": ["a", "b"],
        },
        "chemical": chemical,
        "gpu": gpu,
    }


def replay_example():
    payload = example()
    for side in ("chemical", "gpu"):
        row = payload[side]
        for key in ("M_cand", "p_retry", "ram_output_ids"):
            del row[key]
        row["attempts"] = [
            {"candidates": ["a", "b", "a", "false-positive"], "ram_outputs": ["b", "a"], "retry": False},
            {"candidates": ["a", "false-positive"], "ram_outputs": [], "retry": True},
        ]
    return payload


def silicon_verify(state, instance):
    return instance == "toy" and state in {"a", "b"}


class ModeledTests(unittest.TestCase):
    def test_full_formula_and_both_units(self):
        result = score_comparison(example())
        self.assertEqual(result["evidence"], "modeled")
        self.assertEqual(result["chemical"]["unique_verified_per_success"], 2)
        self.assertEqual(result["chemical"]["expected_verified_per_attempt"], 1)
        self.assertEqual(result["chemical"]["C_verified"], {"usd": 20.5, "wall_plug_j": 41})
        self.assertEqual(result["gpu_over_chemical"], {"usd": 10, "wall_plug_j": 10})
        self.assertEqual(result["passing_units"], ["usd", "wall_plug_j"])
        self.assertTrue(result["meets_10x_any_unit"])
        self.assertTrue(result["meets_10x_dual_unit"])

    def test_raw_population_rate_and_unmatched_deliverables_rejected(self):
        for key in ("raw_population", "raw_flip_rate", "expected_unique_verified"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "unexpected"):
                payload = example()
                payload["chemical"][key] = 1000000000
                score_comparison(payload)
        for outputs in (["a"], ["a", "c"], ["a", "a"], ["a", "b", "c"]):
            with self.subTest(outputs=outputs), self.assertRaises(ValueError):
                payload = example()
                payload["gpu"]["ram_output_ids"] = outputs
                score_comparison(payload)

    def test_invalid_accounting_rejected(self):
        for field, value in (("B_reuse", 0), ("M_cand", 0), ("p_retry", 1.1), ("M_cand", True)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                payload = example()
                payload["chemical"][field] = value
                score_comparison(payload)
        for value in (-1, float("nan"), float("inf"), "1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                payload = example()
                payload["chemical"]["costs"]["C_readout"]["wall_plug_j"] = value
                score_comparison(payload)
        payload = example()
        del payload["chemical"]["costs"]["C_enrich"]
        with self.assertRaisesRegex(ValueError, "C_enrich"):
            score_comparison(payload)

    def test_gate_passes_on_any_single_unit_and_tracks_dual_unit(self):
        payload = example()
        payload["gpu"]["costs"]["C_cal"]["wall_plug_j"] -= 1
        result = score_comparison(payload)
        self.assertEqual(result["gpu_over_chemical"]["usd"], 10)
        self.assertEqual(result["passing_units"], ["usd"])
        self.assertTrue(result["meets_10x_any_unit"])
        self.assertFalse(result["meets_10x_dual_unit"])

        energy_only = example()
        energy_only["gpu"]["costs"]["C_cal"]["usd"] -= 1
        energy_result = score_comparison(energy_only)
        self.assertEqual(energy_result["gpu_over_chemical"]["wall_plug_j"], 10)
        self.assertEqual(energy_result["passing_units"], ["wall_plug_j"])
        self.assertTrue(energy_result["meets_10x_any_unit"])
        self.assertFalse(energy_result["meets_10x_dual_unit"])

        below_both = example()
        below_both["gpu"]["costs"]["C_cal"]["usd"] -= 1
        below_both["gpu"]["costs"]["C_cal"]["wall_plug_j"] -= 1
        below_result = score_comparison(below_both)
        self.assertEqual(below_result["passing_units"], [])
        self.assertFalse(below_result["meets_10x_any_unit"])
        self.assertFalse(below_result["meets_10x_dual_unit"])

    def test_all_retry_is_explicitly_unscorable(self):
        payload = example()
        payload["chemical"]["p_retry"] = 1
        result = score_comparison(payload)
        self.assertEqual(result["chemical"]["C_verified"], {"usd": None, "wall_plug_j": None})
        self.assertEqual(result["gpu_over_chemical"], {"usd": 0, "wall_plug_j": 0})
        payload["gpu"]["p_retry"] = 1
        self.assertEqual(score_comparison(payload)["gpu_over_chemical"], {"usd": None, "wall_plug_j": None})
        self.assertFalse(result["meets_10x_any_unit"])
        self.assertFalse(result["meets_10x_dual_unit"])


class ReplayTests(unittest.TestCase):
    def test_duplicates_and_false_positives_are_billed_without_credit(self):
        result = score_replay(replay_example(), silicon_verify)
        self.assertEqual(result["evidence"], "replayed")
        self.assertEqual(result["chemical"]["M_cand"], 3)
        self.assertEqual(result["chemical"]["p_retry"], 0.5)
        self.assertEqual(result["chemical"]["expected_verified_per_attempt"], 1)

    def test_fabricated_or_partial_ram_is_rejected(self):
        for outputs in (["a"], ["a", "false-positive"], ["a", "a"]):
            with self.subTest(outputs=outputs), self.assertRaises(ValueError):
                payload = replay_example()
                payload["chemical"]["attempts"][0]["ram_outputs"] = outputs
                score_replay(payload, silicon_verify)
        payload = replay_example()
        payload["chemical"]["attempts"][0]["candidates"].remove("b")
        with self.assertRaisesRegex(ValueError, "silicon-verified target"):
            score_replay(payload, silicon_verify)

    def test_retries_cannot_publish_and_verifier_must_be_binary(self):
        payload = replay_example()
        payload["chemical"]["attempts"][1]["ram_outputs"] = ["a"]
        with self.assertRaisesRegex(ValueError, "on retry"):
            score_replay(payload, silicon_verify)
        with self.assertRaisesRegex(ValueError, "bool or 0/1"):
            score_replay(replay_example(), lambda state, instance: "true")
        with self.assertRaisesRegex(ValueError, "rejected by SiliconVerify"):
            score_replay(replay_example(), lambda state, instance: 0)


if __name__ == "__main__":
    unittest.main()
