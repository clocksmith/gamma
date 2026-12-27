from dataclasses import replace
import math
import random
import unittest

from . import gate_a_redox_sim as model
from . import round2_scorer


class RedoxSimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weights, cls.heads, cls.manifest = model.fitted_heads(1)

    def test_fitted_head_pins_and_output_widths(self):
        self.assertEqual(self.manifest["training_layouts"], 456)
        self.assertEqual(self.manifest["patch_weights_sha256"],
                         "3996759b47917f6a29819bc2ae538251c8782889bbf24298a9ff64e61360f565")
        self.assertEqual({head.k for head in self.heads}, {64, 256})
        for head in self.heads:
            self.assertEqual(len(head.patch_counts), head.k)
            self.assertGreater(len(set(head.reference_logits)), 1)
            self.assertEqual(len({sum(counts) for counts in head.patch_counts}), 1)

    def test_local_score_deltas_match_entire_trained_layout(self):
        fitted = model.layout_model.fit(model.layout_cases.training())
        layout = next(model.layout_cases.crops("capture.mjs"))
        for k in (64, 256):
            counts, truth = model.layout_codebook(layout, k)
            width = (k.bit_length() - 1) // 2
            original = model.layout_model.score(fitted, layout)
            for label in (0, 1, k // 3, k - 1):
                bits = format(label, f"0{2 * width}b")
                candidate = list(layout)
                for y in range(2):
                    left = (2 + y) * 16 + 6
                    candidate[left:left + width] = bits[y * width:(y + 1) * width]
                delta = model.layout_model.score(fitted, "".join(candidate)) - original
                local = math.fsum((a - b) * w for a, b, w in
                                  zip(counts[label], counts[truth], self.weights))
                self.assertAlmostEqual(local, delta, places=10)

    def test_differential_passive_transmission_preserves_signed_weights(self):
        weights = (-3, -1, 0, 2, 4)
        decoded = model.optical_weights(weights)
        for a, b in zip(weights, decoded):
            self.assertAlmostEqual(a, b)
        depth_coded = model.optical_weights(weights, calibrated=False)
        self.assertTrue(any(abs(a - b) > 0.25 for a, b in zip(weights, depth_coded)))

    def test_equal_logits_and_symmetric_electrodes_are_uniform(self):
        bath = replace(model.Bath(), electrode_offset_sd_v=0)
        out = model.solve_pulse((0.0,) * 8, 5000, bath)
        self.assertEqual(out["conditional_distribution"], (0.125,) * 8)
        self.assertGreater(out["p_detect"], 0)
        self.assertLess(abs(out["charge_balance_residual_c"]), 1e-13)
        self.assertTrue(0 <= out["terminal_min_surface_fraction"] <= 2)
        self.assertTrue(0 <= out["terminal_bulk_fraction"] <= 2)

    def test_offset_disorder_is_fixed_for_a_lot_and_seed_reproducible(self):
        logits = (0.2, 0.0, -0.8, -1.6)
        a = model.solve_pulse(logits, 20000, lot_seed=5)
        b = model.solve_pulse(logits, 20000, lot_seed=6)
        self.assertEqual(a, model.solve_pulse(logits, 20000, lot_seed=5))
        self.assertNotEqual(a["conditional_distribution"], b["conditional_distribution"])

    def test_fp16_shift_invariance_and_poisson_zero(self):
        logits = (4, 1, -2, -5)
        self.assertEqual(model.fp16_softmax(logits),
                         model.fp16_softmax(tuple(a + 100 for a in logits)))
        self.assertEqual(model.poisson(0, random.Random(19)), 0)
        counts = [model.poisson(44, random.Random(seed)) for seed in range(200)]
        self.assertAlmostEqual(sum(counts) / len(counts), 44, delta=2)

    def test_forward_and_net_are_distinct_on_signed_branches(self):
        low_drive = replace(model.Bath(), total_current_a=2.5e-10, surface_inventory_c=1e-3)
        result = model.solve_pulse((0.0, -5.0, -9.0, -13.0), 1000, low_drive)
        self.assertGreater(result["negative_net_channels"], 0)
        self.assertIsNone(result["net_current_distribution"])
        self.assertAlmostEqual(sum(result["conditional_distribution"]), 1)

    def test_forward_event_limit_recovers_softmax_with_constant_surface_supply(self):
        logits = (0.0, -0.5, -1.0, -2.0)
        bath = replace(model.Bath(), surface_inventory_c=1e-3, drive_tau_s=1e-12,
                       total_current_a=2.5e-10, electrode_offset_sd_v=0.0)
        result = model.solve_pulse(logits, 1000, bath)
        p = model.fp16_softmax(logits)
        self.assertLess(model.tv(p, result["conditional_distribution"]), 1e-6)

    def test_transient_fidelity_and_pulse_delivery_score_separately(self):
        head = self.heads[0]
        result = model.compare(head, self.weights, 500000, model.Bath(), 19, 64)
        self.assertAlmostEqual(
            result["chemical_per_pulse_layout_pass_rate"],
            result["p_detect"] * result["chemical_conditional_layout_pass_rate"],
        )
        reference = dict(zip(map(str, range(head.k)), result["fp16_reference_distribution"]))
        observed = dict(zip(map(str, range(head.k)), result["expected_forward_event_distribution"]))
        checked = round2_scorer.score_fidelity(reference, observed, max_tv=0.05, max_kl_nats=0.05)
        self.assertAlmostEqual(checked["total_variation"], result["tv_fp16_to_expected"])
        self.assertAlmostEqual(
            checked["kl_reference_to_observed_nats"], result["kl_fp16_to_expected"]
        )
        self.assertLess(result["p_detect"], 0.1)


if __name__ == "__main__":
    unittest.main()
