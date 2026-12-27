from array import array
import math
import unittest

from . import bulk_readout_crossover as model
from . import gpu_potts_measure


class BulkAndCrossoverTests(unittest.TestCase):
    def test_magnetization_and_adjacent_spill_preserve_mass(self):
        bins = model.magnetization(2, (0.1, 0.2, 0.3, 0.4))
        self.assertEqual(bins, (0.1, 0.5, 0.4))
        observed = model.neighboring_spill(bins, 0.1)
        self.assertAlmostEqual(math.fsum(observed), 1)
        for actual, expected in zip(observed, (0.115, 0.5, 0.385)):
            self.assertAlmostEqual(actual, expected)

    def test_precision_budget_rejects_bias_counting_cannot_fix(self):
        p = (0.5, 0.49, 0.01)
        q = (0.1, 0.8, 0.1)
        self.assertIsNone(model.precision_budget(p, q)["iid_events_sufficient"])
        adequate = model.precision_budget(p, p)
        self.assertGreater(adequate["iid_events_sufficient"], 1)
        stricter = model.precision_budget(p, p, max_tv=0.02)
        self.assertGreaterEqual(stricter["iid_events_sufficient"], adequate["iid_events_sufficient"])

    def test_exact_matched_histogram_prices_one_deliverable(self):
        for case in model.CASES:
            row = model.bulk_ising_row(case)
            self.assertEqual(row["hypothetical_histogram_values_per_read"], row["n"] + 1)
            self.assertLess(row["reference_crosscheck_max_abs_error"], 1e-12)
            self.assertEqual(row["chemical"]["bulk_boundary_reads"], 1)
            self.assertGreater(row["detected_events_after_correlation_allowance"],
                               row["iid_events_sufficient"])
            self.assertFalse(row["gate_b"]["evidence_qualified_passing_axes"])
            self.assertGreater(row["gpu_sampling_comparator"]["iid_draws_sufficient"], 1)
            self.assertGreater(row["gpu_sampling_comparator"]["usd"],
                               row["gpu_direct_enumeration_comparator"]["usd"])

    def test_codebook_payload_width_does_not_count_as_solutions(self):
        rows = model.bulk_codebook_rows()["rows"]
        self.assertGreater(max(row["histogram_payload_bits_over_one_token_id"]
                               for row in rows), 165)
        for row in rows:
            self.assertEqual(row["independently_verified_task_outputs_per_histogram"], 1)
            self.assertTrue(row["iid_events_sufficient"] is None or row["iid_events_sufficient"] > 1)

    def test_planted_exact_choice_checks_target_with_no_reference_access(self):
        for dense in (False, True):
            case = gpu_potts_measure.instance(8, 64, 7, dense)
            self.assertEqual(model.zero_unary_verified(case), case.planted)
            damaged = array("h", case.unary)
            damaged[case.planted[0]] = 2
            invalid = gpu_potts_measure.Instance(
                case.n, case.k, case.seed, case.dense, damaged, case.links,
                case.pairs, case.compact, case.planted,
            )
            with self.assertRaises(ValueError):
                model.zero_unary_verified(invalid)

    def test_counter_missing_no_gpu_results_are_invented(self):
        result = model.crossover(())
        self.assertEqual(result["groups"], [])
        self.assertEqual(result["n_grid"], (128, 192, 256, 384, 512))
        self.assertEqual(len(result["staged_chemical_curves"]), 40)

    def test_6b_extrapolation_uses_full_timed_starts_and_exposes_alternative(self):
        def row(n, hits, seconds):
            return {
                "n": n, "k": 256, "independent_starts": 100, "verified_hits": hits,
                "including_cpu_verification_seconds": seconds,
                "unique_proven_target_energy": 0, "family": "planted-scalar-equality",
                "case_sha256": str(n), "replicas": 1, "sweeps": 128,
                "temperature_energy_units": 3.0,
            }

        results = model.crossover((row(96, 12, 0.3), row(128, 0, 0.4)))
        group, = results["groups"]
        first, second = group["anchors"]
        self.assertEqual(first["median_full_seconds_per_start"], 0.003)
        self.assertEqual(second["point_hit_probability"], 0)
        self.assertGreater(second["smoothing_for_fit"], 0)
        self.assertEqual(len(group["model_rows"]), 20)
        self.assertEqual(len(group["first_on_grid_crossings"]), 4)
        for prediction in group["model_rows"]:
            self.assertFalse(prediction["evidence_qualified"])
            self.assertGreater(prediction["exact_unary_zero_alternative"]["digital_cpu"]["usd"], 0)


if __name__ == "__main__":
    unittest.main()
