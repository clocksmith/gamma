import math
import unittest
from itertools import product

from . import scorer
from . import track2_potts as model


class PottsTests(unittest.TestCase):
    def test_coupled_fixtures_match_independent_total_energy(self):
        for k in (64, 256):
            case, target = model.fixture(k)
            self.assertEqual(case.energy(target), 0)
            reference = case.conditional_energies(target, 1)
            moved = list(target)
            moved[0] = (moved[0] + 1) % k
            self.assertNotEqual(reference, case.conditional_energies(moved, 1))
            for site in range(len(moved)):
                candidate = list(moved)
                conditional = case.conditional_energies(moved, site)
                for label in range(k):
                    candidate[site] = label
                    self.assertAlmostEqual(
                        case.energy(candidate) - case.energy(moved),
                        conditional[label] - conditional[moved[site]],
                    )

    def test_gibbs_conditionals_preserve_brute_force_joint(self):
        case, _ = model.fixture(3)
        temperature = 0.7
        states = tuple(product(range(3), repeat=4))
        weights = [math.exp(-case.energy(state) / temperature) for state in states]
        partition = sum(weights)
        expected = {state: weight / partition for state, weight in zip(states, weights)}
        for site in range(4):
            next_mass = dict.fromkeys(states, 0.0)
            for state in states:
                p = model.gibbs_probability(case, state, site, temperature)
                for k, probability in enumerate(p):
                    moved = state[:site] + (k,) + state[site + 1:]
                    next_mass[moved] += expected[state] * probability
            for state in states:
                self.assertAlmostEqual(next_mass[state], expected[state])

    def test_equal_doses_match_gibbs_conditioned_on_bound(self):
        for k in (64, 256):
            case, target = model.fixture(k)
            energies = case.conditional_energies(target, 2)
            occupied, coverage = model.ligand_binding(energies, (1 / k,) * k, 0.7, 1)
            p = model.gibbs_probability(case, target, 2, 0.7)
            for a, b in zip(occupied, p):
                self.assertAlmostEqual(a, b)
            self.assertGreater(coverage, 0)
            self.assertLess(coverage, 1)

    def test_ligand_occupancy_and_dose_ceiling(self):
        for k in (64, 256):
            probabilities, occupancy = model.ligand_binding((0.0,) * k, (1 / k,) * k, 1, 1)
            self.assertEqual(probabilities, (1 / k,) * k)
            self.assertAlmostEqual(occupancy, 0.5)
        biased, _ = model.ligand_binding((0, 0), (0.75, 0.25), 1, 1)
        self.assertAlmostEqual(biased[0], 0.75)
        with self.assertRaises(ValueError):
            model.ligand_binding((0, 0), (0.51, 0.5), 1, 1)

    def test_cdf_boundary_and_terminal_zero_mass(self):
        self.assertEqual(model.categorical_draw((0.0, 0.25, 0.75), 0), 1)
        self.assertEqual(model.categorical_draw((0.25, 0.0, 0.75), 0.25), 2)
        self.assertEqual(model.categorical_draw((0.3, 0.699999999999999, 0.0),
                                                math.nextafter(1, 0)), 1)

    def test_replay_pays_for_repeats_without_counting_them_as_unique(self):
        for k in (64, 256):
            report = model.fixture_replay(k)
            self.assertEqual(report, model.fixture_replay(k))
            self.assertEqual(report["target_energy"], 0.0)
            self.assertEqual(report["candidates_checked"], 24)
            self.assertEqual(report["unique_verified"], 1)
            self.assertGreater(report["candidates_passing"], 1)

    def test_per_site_operations_and_quadratic_argument_storage(self):
        for k in (64, 256):
            work = model.kernel_work(k, 4)
            self.assertEqual(work.coupling_bytes, 10 * k)
            self.assertEqual(work.energy_adds, 4 * k)
            self.assertEqual(work.exponentials, k)
            self.assertEqual(work.partition_adds, k - 1)
            self.assertEqual(work.cdf_scan_adds, 2 * k - 2)
            self.assertGreater(work.prng_integer_ops, 0)
        _, small = model.categorical_gpu(64, 64)
        _, large = model.categorical_gpu(64, 256)
        self.assertGreater(large["FP16_table_bytes_per_task"],
                           15 * small["FP16_table_bytes_per_task"])

    def test_ceiling_ties_total_dose_but_not_species_refresh(self):
        _, small = model.categorical_chemical(64, 64)
        _, large = model.categorical_chemical(64, 256)
        self.assertAlmostEqual(64 * small["concentration_per_species"], 1)
        self.assertAlmostEqual(256 * large["concentration_per_species"], 1)
        self.assertAlmostEqual(small["equal_affinity_site_occupation"],
                               large["equal_affinity_site_occupation"])
        self.assertLess(large["productive_refresh_factor"], small["productive_refresh_factor"])
        self.assertEqual(large["pair_control_channels"], small["pair_control_channels"] * 16)

    def test_equality_gpu_saves_pair_work_and_keeps_all_softmax_operations(self):
        dense = model.kernel_work(256, 4)
        equality = model.kernel_work(256, 4, "equality")
        self.assertEqual(equality.energy_adds, 4)
        self.assertEqual(equality.coupling_bytes, 2 * (256 + 4))
        self.assertEqual(dense.exponentials, equality.exponentials)
        self.assertEqual(dense.cdf_scan_adds, equality.cdf_scan_adds)
        dense_cost, _ = model.categorical_gpu(96, 256)
        equality_cost, _ = model.categorical_gpu(96, 256, pair_model="equality")
        self.assertLess(equality_cost.total.usd, dense_cost.total.usd)
        self.assertLess(equality_cost.total.joules, dense_cost.total.joules)

    def test_free_pair_controls_only_favors_chemistry_and_preserves_deliverable(self):
        priced = model.potts_row(256, 128)
        free = model.potts_row(256, 128, free_pair_controls=True)
        self.assertEqual(priced["digital_gpu"], free["digital_gpu"])
        self.assertEqual(priced["canonical_payload"]["contract"],
                         free["canonical_payload"]["contract"])
        self.assertEqual(priced["chemical"]["p_retry"], free["chemical"]["p_retry"])
        self.assertLess(free["chemical"]["usd_per_verified"],
                        priced["chemical"]["usd_per_verified"])

    def test_canonical_payloads_score_the_same_targets_and_costs(self):
        output = model.audit(sweep=True)
        self.assertEqual(len(output["sweep"]), 576)
        self.assertEqual(len(output["free_dense_pair_control_upper_bound"]), 18)
        self.assertEqual({(row["n"], row["k"]) for row in output["default"]},
                         set(product((64, 96, 128), (64, 256))))
        for row in output["default"] + output["sweep"] + output["free_dense_pair_control_upper_bound"]:
            result = scorer.score_comparison(row["canonical_payload"])
            self.assertTrue(math.isclose(result["gpu_over_chemical"]["usd"],
                                         row["chemical_advantage_vs_gpu"]["dollars"],
                                         rel_tol=1e-10))
            self.assertTrue(math.isclose(result["gpu_over_chemical"]["wall_plug_j"],
                                         row["chemical_advantage_vs_gpu"]["joules"],
                                         rel_tol=1e-10))


if __name__ == "__main__":
    unittest.main()
