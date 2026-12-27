import math
import unittest

from projects.chemical_inference.round2.gpu_potts_measure import (
    frustrated_instance, instance, power_rails, reference_threshold, restarts_for, wilson,
)


class PottsMeasureTests(unittest.TestCase):
    def test_unique_zero_cost_and_reproducible_fixture(self):
        for dense in (False, True):
            with self.subTest(dense=dense):
                case = instance(12, 8, 31, dense)
                self.assertEqual(case.digest(), instance(12, 8, 31, dense).digest())
                self.assertNotEqual(case.digest(), instance(12, 8, 32, dense).digest())
                self.assertEqual(case.cost(case.planted), 0)
                for site, current in enumerate(case.planted):
                    state = list(case.planted)
                    for new in range(case.k):
                        if new != current:
                            state[site] = new
                            self.assertGreater(case.cost(state), 0)

    def test_dense_directed_packing_matches_total_energy_deltas(self):
        case = instance(12, 8, 7, True)
        state = list(range(8)) + [1, 2, 3, 4]
        for i in range(case.n):
            def local(a):
                return case.unary[i*case.k + a] + sum(
                    case.pairs[(ix*case.k + state[case.links[ix]])*case.k + a]
                    for ix in range(i*case.degree, (i+1)*case.degree)
                )
            changed = state.copy()
            changed[i] = (state[i] + 2) % case.k
            self.assertEqual(case.cost(changed) - case.cost(state),
                             local(changed[i]) - local(state[i]))

    def test_signed_reference_is_attainable_without_planted_label(self):
        for dense in (False, True):
            with self.subTest(dense=dense):
                case = frustrated_instance(12, 8, 31, dense)
                self.assertEqual(case.planted, ())
                self.assertIn(case.objective, ("signed",))
                threshold, state = reference_threshold(case)
                self.assertEqual(case.cost(state), threshold)
                self.assertEqual(reference_threshold(case), (threshold, state))
                self.assertLess(min(case.compact), 0)
                self.assertGreater(max(case.compact), 0)

    def test_improper_state_rejected(self):
        c = instance(8, 2, 11, False)
        with self.assertRaises(ValueError):
            c.cost([-1] * c.n)

    def test_power_rail_parse_preserves_boundary_and_units(self):
        line = "GPU 51% VDD_GPU_SOC 8162mW/7918mW VDD_CPU_CV 1371/453 VIN_SYS_5V0 3229mW/3230mW"
        self.assertEqual(power_rails(line),
                         {"VDD_GPU_SOC": 8.162, "VDD_CPU_CV": 1.371, "VIN_SYS_5V0": 3.229})
        self.assertEqual(power_rails("RAM 2112/15387MB"), {})

    def test_hit_intervals_and_restart_targets(self):
        self.assertIsNone(restarts_for(0))
        self.assertEqual(restarts_for(1), 1)
        self.assertEqual(restarts_for(0.002), 3451)
        self.assertEqual(wilson(0, 1024)[0], 0)
        self.assertEqual(wilson(0, 3072)[0], 0)
        self.assertEqual(wilson(3072, 3072)[1], 1)
        self.assertGreater(wilson(0, 1024)[1], 0.002)
        self.assertLess(wilson(0, 3072)[1], 0.002)
        count = restarts_for(0.02)
        self.assertLessEqual(math.exp(count * math.log1p(-0.02)), 0.001)
        self.assertGreater(math.exp((count - 1) * math.log1p(-0.02)), 0.001)


if __name__ == "__main__":
    unittest.main()
