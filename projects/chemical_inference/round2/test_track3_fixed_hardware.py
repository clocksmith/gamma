from dataclasses import replace
import math
import unittest

from projects.chemical_inference.full_ledger.track3_redox import Workload
from projects.chemical_inference.round2.track3_fixed_hardware import (
    Bank, GPU_DENSITY_185, check_grid, integer_crossovers, minimum_receiver_frames, model, receiver,
)


class HardwareTests(unittest.TestCase):
    def test_receiver_and_life(self):
        bank = Bank()
        default = receiver(bank, 256)
        self.assertAlmostEqual(default["shuttle_leg_s"], 50e-9**2/(2*7e-10))
        self.assertLess(default["sigma_margin"], default["required_sigma_margin"])
        aged = receiver(replace(bank, irreversible_loss_per_cycle=1e-9), 256)
        self.assertLess(aged["effective_lifetime_cycles"], bank.max_lifetime_cycles)
        self.assertGreaterEqual(aged["end_life_inventory_fraction"], 0.9)
        self.assertLess(aged["mean_transfer_events"], default["mean_transfer_events"])
        self.assertAlmostEqual(default["limit_loss_hazard_at_requested_lifetime"], 1.05360516e-12)

    def test_minimum_frames_and_link(self):
        bank = Bank()
        frame = minimum_receiver_frames(bank, 256)
        self.assertGreater(frame, 1)
        self.assertFalse(receiver(replace(bank, frames=frame-1), 256)
                         ["passes_illustrative_gaussian_receiver_budget"])
        self.assertTrue(receiver(replace(bank, frames=frame), 256)
                        ["passes_illustrative_gaussian_receiver_budget"])
        self.assertIsNone(minimum_receiver_frames(bank, 256, 1))
        work = Workload(k=256, draws=8192)
        nominal = model(work, bank)
        streamed = model(work, replace(bank, stream_logits=True))
        self.assertAlmostEqual(nominal["raw_board_bytes_s_at_one_byte_per_conversion"], 188.74368e9)
        self.assertGreater(streamed["seconds_per_attempt"], nominal["seconds_per_attempt"])

    def test_density_identity_and_any_unit(self):
        row = model(Workload(k=256, draws=512, targets=1, total_target_mass=0.01), Bank(),
                    GPU_DENSITY_185)
        density = row["cost_density"]
        self.assertAlmostEqual(density["gpu_w_per_usd_h"], 185.0)
        self.assertTrue(math.isclose(density["density_ratio"], density["observed_eta_usd_over_eta_j"]))
        ratio = row["score"]["gpu_over_chemical"]
        self.assertEqual(row["score"]["meets_10x_any_unit"], any(v >= 10 for v in ratio.values()))
        self.assertEqual(row["score"]["meets_10x_dual_unit"], all(v >= 10 for v in ratio.values()))

    def test_fabrication_and_bank_sensitivity(self):
        work = Workload(k=64, draws=512, targets=1, total_target_mass=0.01)
        original = model(work, Bank())
        short_life = model(work, replace(Bank(), max_lifetime_cycles=1_000_000_000))
        key = "wall_plug_j"
        self.assertLess(short_life["score"]["gpu_over_chemical"][key],
                        original["score"]["gpu_over_chemical"][key])
        local_retry = model(work, replace(Bank(), exclusive_coupler=False))
        self.assertAlmostEqual(local_retry["physical_die_rounds"] / original["physical_die_rounds"],
                               1 / local_retry["local_one_hot_acceptance"])

    def test_exact_integer_crossover_for_never_pass_and_easy_case(self):
        normal = integer_crossovers(256, Bank())
        self.assertIsNone(normal["wall_plug_j"]["first_integer_n"])
        self.assertLess(normal["wall_plug_j"]["supremum_ratio"], 10)
        easy = replace(Bank(), board_w=0, board_usd_h=0, die_fab_j=0, die_fab_usd=0)
        for unit, result in integer_crossovers(256, easy).items():
            n = result["first_integer_n"]
            self.assertIsNotNone(n)
            self.assertGreaterEqual(model(Workload(k=256, updates=n), easy)
                                    ["score"]["gpu_over_chemical"][unit], 10)
            if n > 1:
                self.assertLess(model(Workload(k=256, updates=n-1), easy)
                                ["score"]["gpu_over_chemical"][unit], 10)

    def test_crossovers_are_grid_specific(self):
        report = check_grid((96, 128), (64,))
        for case in report.values():
            cutoff = case["first_n_on_this_grid"]["64"]["wall_plug_j"]
            if cutoff:
                self.assertIn(cutoff, (96, 128))


if __name__ == "__main__":
    unittest.main()
