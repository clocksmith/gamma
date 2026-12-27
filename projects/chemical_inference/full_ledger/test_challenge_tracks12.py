from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import unittest

from projects.chemical_inference.full_ledger.challenge_tracks12 import (
    TERMS, arrival_probability, audited_accounting, centered_disorder_examples, check_track_row,
    concentration_ceiling, favorable_cost_ceiling, hit_with_refresh, inspect_rows, stress_grid,
    supply_check, survivor_precision, verify_file,
)


def fixture():
    contract = {"instance_id": "fixture", "verifier_id": "fixture-id-check",
                "output_encoding": "canonical integer", "target_ids": ["1", "2"]}
    side = {"B_reuse": 2, "M_cand": 10, "p_retry": 0.5, "ram_output_ids": ["1", "2"],
            "costs": {name: {"usd": 2, "wall_plug_j": 4} for name in TERMS}}
    gpu = deepcopy(side)
    gpu["p_retry"] = 0
    return {"schema": "c_verified/v1", "contract": contract, "chemical": side, "gpu": gpu}


class IndependentChallengeTests(unittest.TestCase):
    def test_frozen_bytes_and_tampering(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "artifact.json"
            path.write_bytes(b"{}\n")
            digest = sha256(b"{}\n").hexdigest()
            self.assertEqual(verify_file(path, digest), b"{}\n")
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_file(path, digest)

    def test_recompute_amortization_retry_and_ratios(self):
        payload = fixture()
        row = audited_accounting(payload)
        self.assertEqual(row["chemical"], {"usd": 11, "wall_plug_j": 22})
        self.assertEqual(row["gpu"], {"usd": 5.5, "wall_plug_j": 11})
        replay = inspect_rows({"default": [{"canonical_payload": payload}]})["/default/0/canonical_payload"]
        self.assertEqual(replay["free_programming_perfect_delivery_ceiling"],
                         {"usd": 1.375, "wall_plug_j": 1.375})
        self.assertEqual(replay["ratio"], row["ratio"])
        self.assertEqual(favorable_cost_ceiling(payload), {"usd": 1.375, "wall_plug_j": 1.375})
        self.assertEqual(payload["chemical"]["p_retry"], 0.5)
        payload["chemical"]["p_retry"] = 1
        self.assertEqual(audited_accounting(payload)["ratio"], {"usd": 0, "wall_plug_j": 0})
        energy_win = fixture()
        energy_win["gpu"]["p_retry"] = 0.5
        for name in TERMS:
            energy_win["gpu"]["costs"][name]["wall_plug_j"] *= 10
        scored = audited_accounting(energy_win)
        self.assertEqual(scored["passing_units"], ["wall_plug_j"])
        self.assertTrue(scored["meets_10x_arithmetic"])
        self.assertFalse(scored["meets_10x_dual_unit"])

    def test_duplicate_or_wrong_deliverable_rejected(self):
        payload = fixture()
        payload["chemical"]["ram_output_ids"] = ["1", "1"]
        with self.assertRaises(ValueError):
            audited_accounting(payload)
        payload["chemical"]["ram_output_ids"] = ["1", "3"]
        with self.assertRaises(ValueError):
            audited_accounting(payload)

    def test_false_survival_charges_candidates_and_lowers_precision(self):
        low, low_total = survivor_precision(1e-5, 0.70, 1e-6)
        high, high_total = survivor_precision(1e-5, 0.70, 1e-4)
        self.assertGreater(low, high)
        self.assertGreater(high_total, low_total)
        self.assertAlmostEqual(high * high_total, 7e-6)
        self.assertEqual(survivor_precision(0, 1, 1e-4), (0, 1e-4))
        self.assertEqual(hit_with_refresh(0, 1000), 0)

    def test_copied_candidates_have_a_lower_independent_hit_rate(self):
        self.assertAlmostEqual(hit_with_refresh(0.1, 2), 0.19)
        self.assertAlmostEqual(hit_with_refresh(0.1, 2, 0.5), 0.145)
        self.assertAlmostEqual(hit_with_refresh(0.1, 99, 0), 0.1)
        self.assertAlmostEqual(hit_with_refresh(1e-15, 500), 5e-13, delta=1e-24)
        self.assertEqual(hit_with_refresh(1, 0), 0)

    def test_sequential_kinetics_and_finite_pool(self):
        self.assertAlmostEqual(arrival_probability(1, 1), -math.expm1(-1))
        self.assertAlmostEqual(arrival_probability(1, 1, 2), 1 - 3 * math.exp(-2))
        self.assertLess(arrival_probability(0.2, 1, 16), arrival_probability(0.2, 1, 1))
        self.assertGreater(arrival_probability(1000, 1, 16), 0.999)
        result = supply_check(1_000_000, 1000, 32, 0.001)
        self.assertEqual(result["max_mean_independent_read_fraction"], 0.03125)
        self.assertEqual(result["starting_pool_needed_at_mean"], 32_000_000)

    def test_common_concentration_offset_and_independent_species_ceiling(self):
        k64 = concentration_ceiling(64, 1e-6, 20e-9, 96, 1e6)
        k256 = concentration_ceiling(256, 1e-6, 20e-9, 96, 1e6)
        crowded = concentration_ceiling(256, 1e-6, 20e-9, 96, 1e6, species_per_site=4)
        self.assertEqual(k64["per_species_molar"] / k256["per_species_molar"], 4)
        self.assertEqual(k256["mean_serial_association_s"] / k64["mean_serial_association_s"], 4)
        self.assertEqual(crowded["mean_serial_association_s"] / k256["mean_serial_association_s"], 4)
        self.assertTrue(crowded["common_logit_offset_preserves_softmax"])
        sensitivity = centered_disorder_examples(64, 0.15)
        self.assertLess(sensitivity["target_disfavored"], sensitivity["shared_shift"])
        self.assertGreater(sensitivity["target_favored"], sensitivity["exchangeable_offset_mean"])

    def test_reported_funnel_and_failed_arithmetic(self):
        payload = fixture()
        f = 0.01
        precision = 0.007 / (0.007 + 0.000099)
        p_delivery = hit_with_refresh(precision, 10) * 0.95
        payload["chemical"]["p_retry"] = 1 - p_delivery
        row = {
            "canonical_payload": payload, "n": 80, "k": 2,
            "chemical": {"batch_retry": 0.05},
            "physics": {"prefilter_pass_probability": f, "leakage": 1e-4,
                        "read_precision": precision, "anneal_seconds": 1,
                        "relaxation_seconds": 2, "kinetic_completion": -math.expm1(-0.5)},
        }
        self.assertAlmostEqual(check_track_row(row)["survivor_fraction"], 0.007099)
        row["physics"]["read_precision"] = 1.0
        with self.assertRaisesRegex(ValueError, "survivor_precision"):
            check_track_row(row)

    def test_stress_grid_matches_requested_regimes(self):
        result = stress_grid()
        self.assertEqual(len(result["binary"]), 9)
        self.assertEqual(len(result["categorical"]), 12)
        self.assertEqual({row["n"] for row in result["binary"]}, {80, 96, 128})
        self.assertEqual({row["k"] for row in result["categorical"]}, {64, 256})


if __name__ == "__main__":
    unittest.main()
