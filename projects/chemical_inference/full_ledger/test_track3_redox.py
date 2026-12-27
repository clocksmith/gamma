from dataclasses import replace
from itertools import product
import math
import unittest

from projects.chemical_inference.full_ledger.track3_redox import (
    E_CHARGE_C, THERMAL_V, GPU, Redox, Workload, canonical_payload, comparison, delivery_probability,
    exclusive_probabilities, gpu_ledger, physics, redox_ledger,
    uniform_one_hot_probability, verified_unique,
)


class PhysicsTests(unittest.TestCase):
    def test_diffusion_times_and_per_frame_shuttles(self):
        near = physics(Redox(gap_nm=50))
        far = physics(Redox(gap_nm=100))
        self.assertAlmostEqual(near["diffusion_leg_s"] * 1e6, 1.7857142857)
        self.assertAlmostEqual(far["diffusion_leg_s"] / near["diffusion_leg_s"], 4)
        self.assertGreater(far["redox_cycle_s"], far["dwell_s"])
        self.assertAlmostEqual(near["tia_per_channel_w_if_fully_parallel"], 0.1 / 4096)

    def test_current_shot_noise_drift_and_fouling(self):
        reference = Redox(mol=100, fouling_per_cycle=0)
        near = physics(reference)
        few = physics(replace(reference, mol=20))
        aged = physics(replace(reference, fouling_per_cycle=1e-6))
        averaged = physics(replace(reference, read_frames=4))
        drifted = physics(replace(reference, residual_drift_v=0.01))
        self.assertAlmostEqual(near["single_electrode_current_a"],
                               E_CHARGE_C * 100 / near["redox_cycle_s"])
        self.assertAlmostEqual(few["count_event_cv"] / near["count_event_cv"], math.sqrt(5))
        self.assertAlmostEqual(averaged["count_event_cv"], near["count_event_cv"] / 2)
        self.assertAlmostEqual(averaged["open_like_occupancy_cv"], near["open_like_occupancy_cv"])
        self.assertLess(aged["single_electrode_current_a"], near["single_electrode_current_a"])
        self.assertGreater(drifted["bounded_drift_quantization_tv"],
                           near["bounded_drift_quantization_tv"])
        self.assertAlmostEqual(near["single_electron_counter_voltage_v"], E_CHARGE_C / 200e-15)
        self.assertAlmostEqual(near["counter_electrons_per_thermal_step"], THERMAL_V * 200e-15 / E_CHARGE_C)

    def test_conditioned_bernoulli_softmax_and_common_offset(self):
        logits = (-2.0, 0.5, 1.0)
        one, conditional = exclusive_probabilities(logits)
        odds = [math.exp(x) for x in logits]
        explicit = [o / math.prod(1 + v for v in odds) for o in odds]
        self.assertAlmostEqual(one, sum(explicit))
        for got, want in zip(conditional, explicit, strict=True):
            self.assertAlmostEqual(got, want / one)
        shifted_one, shifted_conditional = exclusive_probabilities(tuple(x + 3 for x in logits))
        self.assertNotAlmostEqual(shifted_one, one)
        for got, want in zip(conditional, shifted_conditional, strict=True):
            self.assertAlmostEqual(got, want)
        for k in (64, 256):
            best, _ = exclusive_probabilities((-math.log(k - 1),) * k)
            self.assertAlmostEqual(best, uniform_one_hot_probability(k))
            self.assertLess(best, 0.372)

    def test_tia_spec_and_capacity_enforced(self):
        with self.assertRaises(ValueError):
            Redox(tia_w=0.101)
        with self.assertRaises(ValueError):
            redox_ledger(Workload(k=64), Redox(cavities=32, parallel_readout_channels=32))


class LedgerTests(unittest.TestCase):
    def test_exact_fixture_excludes_false_positives_and_deduplicates(self):
        self.assertEqual(verified_unique([1, 1, 2, 9, 8, 9], frozenset({1, 2})), {1, 2})
        witness = 0.0
        weights = (0.25, 0.25, 0.5)
        for seq in product(range(3), repeat=5):
            if verified_unique(list(seq), frozenset({0, 1})) == {0, 1}:
                witness += math.prod(weights[z] for z in seq)
        self.assertAlmostEqual(delivery_probability(5, 2, 0.25), witness)
        self.assertAlmostEqual(delivery_probability(40, 1, 0.001), 1 - 0.999**40)
        self.assertEqual(delivery_probability(1, 2, 0.25), 0)

    def test_wait_reset_and_batch_retry_pay_without_extra_credit(self):
        workload = Workload(k=64, draws=192, targets=2, total_target_mass=0.01)
        base = Redox()
        nominal = redox_ledger(workload, base)
        reject = redox_ledger(workload, replace(base, exclusive_coupler=False))
        degraded = redox_ledger(workload, replace(base, target_mass_retention=0.5))
        extra_abort = redox_ledger(replace(workload, system_abort=0.5), base)
        self.assertAlmostEqual(reject["physical_rounds_per_attempt"] /
                               nominal["physical_rounds_per_attempt"], 1 / uniform_one_hot_probability(64))
        self.assertEqual(reject["candidates_checked"], workload.draws)
        self.assertGreater(degraded["p_retry"], nominal["p_retry"])
        self.assertEqual(degraded["terms_j"], nominal["terms_j"])
        self.assertEqual(nominal["terms_j"], extra_abort["terms_j"])
        self.assertAlmostEqual(extra_abort["j_per_verified"] / nominal["j_per_verified"], 1.998)
        self.assertAlmostEqual(nominal["expected_delivered_unique"], 2 * (1 - nominal["p_retry"]))

    def test_k_mux_reuse_and_gpu_fusion(self):
        workload = Workload(k=64)
        nominal = Redox()
        row = comparison(workload, nominal)
        large_k = redox_ledger(replace(workload, k=256), nominal)
        muxed = redox_ledger(workload, replace(nominal, parallel_readout_channels=256))
        less_reuse = redox_ledger(workload, replace(nominal, reuse=10_000))
        self.assertEqual(large_k["groups"], 16)
        self.assertEqual(large_k["physical_rounds_per_attempt"],
                         4 * row["redox"]["physical_rounds_per_attempt"])
        self.assertGreater(muxed["terms_j"]["readout"], row["redox"]["terms_j"]["readout"])
        self.assertAlmostEqual(less_reuse["terms_j"]["fab_prep_amort"],
                               100 * row["redox"]["terms_j"]["fab_prep_amort"])
        materialized = gpu_ledger(workload, GPU(), materialize_logits=True)
        self.assertGreater(materialized["io_s"], row["gpu"]["io_s"])
        self.assertEqual(row["gpu"]["expected_delivered_unique"],
                         row["redox"]["expected_delivered_unique"])
        self.assertLess(row["tenfold_headroom"]["max_fab_prep_usd_per_module"], 0)

    def test_whole_chip_power_cap_includes_control_and_drive(self):
        workload = Workload(k=64, draws=64)
        uncapped = redox_ledger(workload, Redox())
        with self.assertRaisesRegex(ValueError, "whole-chip cap"):
            redox_ledger(workload, Redox(whole_chip_cap_w=0.1))
        capped = redox_ledger(workload, Redox(whole_chip_cap_w=0.1, tia_w=0.04))
        for key in ("acquisition_chip_w", "digital_chip_w", "check_chip_w"):
            self.assertLessEqual(capped[key], math.nextafter(0.1, math.inf))
        self.assertGreater(capped["digital_s_per_round"], uncapped["digital_s_per_round"])
        self.assertGreater(capped["nonfab_average_wall_w"], capped["average_chip_w"])

    def test_canonical_cost_basis_and_ratio(self):
        workload = Workload(k=64, draws=64, targets=1, total_target_mass=0.01)
        row = comparison(workload, Redox())
        canonical = canonical_payload("unit", row)
        self.assertEqual(canonical["contract"]["target_ids"], ["0"])
        side = canonical["chemical"]
        fab = side["costs"]["C_fab_prep"]
        self.assertAlmostEqual(fab["wall_plug_j"] / side["B_reuse"],
                               row["redox"]["terms_j"]["fab_prep_amort"])
        self.assertAlmostEqual(side["p_retry"], row["redox"]["p_retry"])
        self.assertAlmostEqual(side["M_cand"], workload.draws)

    def test_zero_delivery_has_no_finite_cost(self):
        row = redox_ledger(Workload(k=64, draws=4), Redox(target_mass_retention=0))
        self.assertEqual(row["p_retry"], 1)
        self.assertIsNone(row["j_per_verified"])
        self.assertIsNone(row["usd_per_verified"])
        self.assertGreater(row["terms_j"]["sil_check"], 0)


if __name__ == "__main__":
    unittest.main()
