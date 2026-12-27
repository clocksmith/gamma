"""Checks for the closed-form funnel and the ledger. Standard library only.

    python3 -m unittest discover -s ledger -p 'test_*.py'    (from projects/chemical_inference)
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import funnel  # noqa: E402
import ledger  # noqa: E402


class Depletion(unittest.TestCase):
    def test_yield_is_enrichment_to_the_minus_exposed_sites(self):
        for enrichment in (1.1, 2.0, 10.0):
            for exposed in (0, 1, 5, 20):
                s = 1.0 / enrichment
                self.assertAlmostEqual(funnel.depletion_survival(exposed, s), funnel.depletion_yield_at_enrichment(enrichment, exposed), places=15)
                self.assertAlmostEqual(funnel.depletion_survival(exposed, s) / funnel.depletion_survival(exposed + 1, s), enrichment, places=12)

    def test_twenty_open_sites_and_ten_fold_enrichment_leaves_1e_minus_20(self):
        self.assertAlmostEqual(funnel.depletion_yield_at_enrichment(10.0, 20) / 1e-20, 1.0, places=9)

    def test_cap_at_yield_floor(self):
        self.assertAlmostEqual(funnel.depletion_enrichment_cap(20, math.exp(-2)), math.exp(0.1), places=12)
        self.assertEqual(funnel.depletion_enrichment_cap(0, 0.5), math.inf)
        cap = funnel.depletion_enrichment_cap(7, 0.3)
        self.assertAlmostEqual(funnel.depletion_yield_at_enrichment(cap, 7), 0.3, places=12)


class ClosureSelection(unittest.TestCase):
    def closure(self, **kw):
        base = dict(seal_exposure=1.7, discrimination=1e4, circle_recovery=1.0, linear_leak=1e-6)
        base.update(kw)
        return funnel.Closure(**base)

    def test_single_mismatch_enrichment_never_exceeds_discrimination(self):
        for discrimination in (10.0, 1e3, 1e5):
            previous = math.inf
            for exposure in (1e-4, 1e-2, 0.3, 1.0, 3.0, 10.0):
                for leak in (0.0, 1e-6, 1e-3):
                    c = funnel.Closure(exposure, discrimination, linear_leak=leak)
                    ratio = c.survival(8) / c.survival(7, 1, 0)
                    self.assertLessEqual(ratio, discrimination * (1 + 1e-9))
                    self.assertGreaterEqual(ratio, 1.0 - 1e-12)
                c = funnel.Closure(exposure, discrimination)
                ratio = c.q_match() / c.q_mismatch()
                self.assertLess(ratio, previous)  # falls as sealing runs longer
                previous = ratio

    def test_frustrated_target_is_not_enriched_by_closure(self):
        c = self.closure(linear_leak=1e-4)
        target = c.survival(matched=6, open_sites=2)
        self.assertAlmostEqual(target, 1e-4, places=15)
        self.assertAlmostEqual(target / c.survival(matched=5, open_sites=3), 1.0, places=12)
        self.assertAlmostEqual(target / c.survival(matched=5, mismatched=1, open_sites=2), 1.0, places=12)

    def test_second_digestion_does_not_square_mismatch_enrichment(self):
        c = self.closure(linear_leak=1e-9)
        one = c.survival(8) / c.survival(7, 1, 0)
        two = c.survival(8, digest_passes=2) / c.survival(7, 1, 0, digest_passes=2)
        self.assertLess(two, one * 1.01)          # sealed decoys survive again
        self.assertLess(two, one ** 2 / 100)

    def test_second_digestion_does_square_the_leak_of_unclosed_decoys(self):
        c = self.closure(linear_leak=1e-3)
        self.assertAlmostEqual(c.survival(7, 0, 1), 1e-3, places=15)                  # an open site never seals
        self.assertAlmostEqual(c.survival(7, 0, 1, digest_passes=2), 1e-6, places=15)
        one = c.survival(8) / c.survival(7, 0, 1)
        two = c.survival(8, digest_passes=2) / c.survival(7, 0, 1, digest_passes=2)
        # The target's own unclosed fraction is digested again too, so the gain is a little under 1/leak.
        self.assertAlmostEqual(two / one, 1e3 * c.survival(8, digest_passes=2) / c.survival(8), delta=1e-6)
        self.assertGreater(two / one, 990.0)
        self.assertLess(two / one, 1000.0)

    def test_yield_compounds_across_passes(self):
        self.assertAlmostEqual(0.2 ** 2, 0.04, places=15)
        exposure = funnel.exposure_for_yield(8, 0.2, 1.0, 1e-6)
        c = funnel.Closure(exposure, 1e4, linear_leak=1e-6)
        self.assertAlmostEqual(c.survival(8), 0.2, places=12)

    def test_proposed_bench_threshold_needs_more_than_the_stated_discrimination(self):
        exposure = funnel.exposure_for_yield(8, 0.2)
        for discrimination in (1e3, 1e4):
            c = funnel.Closure(exposure, discrimination)
            self.assertLess(c.survival(8) / c.survival(7, 1, 0), 1e5)

    def test_monte_carlo_agrees_with_closed_form(self):
        c = funnel.Closure(seal_exposure=1.2, discrimination=5.0, open_discrimination=40.0, circle_recovery=0.9, linear_leak=0.05)
        for case in ((6, 0, 0), (5, 1, 0), (4, 1, 1)):
            exact = c.survival(*case)
            estimate = funnel.simulate_closure_survival(c, *case, molecules=200_000, seed=128)
            sigma = math.sqrt(exact * (1 - exact) / 200_000)
            self.assertLess(abs(estimate - exact), 5 * sigma, case)

    def test_open_target_loses_to_a_decoy_that_can_close(self):
        c = self.closure(linear_leak=1e-4)
        target = c.survival(matched=6, open_sites=2)
        self.assertLess(target / c.survival(matched=8), 1.0)           # at most 1 against a decoy with no open site
        self.assertLess(target / c.survival(matched=7, mismatched=1), 1.0)

    def test_finite_open_discrimination_lets_an_open_target_close(self):
        c = funnel.Closure(seal_exposure=1.2, discrimination=5.0, open_discrimination=40.0, linear_leak=0.0)
        self.assertGreater(c.survival(matched=6, open_sites=2), 0.0)

    def test_rechallenges_raise_the_bound_to_a_power(self):
        c = self.closure(linear_leak=0.0)
        one = c.survival(8) / c.survival(7, 1, 0)
        self.assertLessEqual(one, c.discrimination)
        self.assertLessEqual(one ** 3, c.discrimination ** 3)
        self.assertGreater(one ** 3, c.discrimination)

    def test_a_route_that_ignores_the_sites_caps_enrichment(self):
        for anyway in (1e-6, 1e-4, 1e-2):
            c = self.closure(linear_leak=0.0, closed_anyway=anyway)
            target, decoy = c.survival(8), c.survival(7, 1, 0)
            self.assertLessEqual(target / decoy, target / (c.circle_recovery * anyway) * (1 + 1e-12))
            self.assertLessEqual(target / decoy, c.discrimination)
        # With repeated digestion the cap uses the circle's survival over all digestions.
        worn = funnel.Closure(1.7, 1e9, circle_recovery=0.8, linear_leak=0.0, closed_anyway=1e-3)
        ratio = worn.survival(8, digest_passes=2) / worn.survival(7, 1, 0, digest_passes=2)
        self.assertLessEqual(ratio, worn.survival(8, digest_passes=2) / (0.8 ** 2 * 1e-3) * (1 + 1e-12))
        self.assertGreater(ratio, worn.survival(8, digest_passes=2) / (0.8 * 1e-3))
        # The discussed mark of 1e5 at 20 percent yield needs that route below 2e-6.
        exposure = funnel.exposure_for_yield(8, 0.2)
        ok = funnel.Closure(exposure, 1e9, closed_anyway=1e-6)
        bad = funnel.Closure(exposure, 1e9, closed_anyway=4e-6)
        self.assertGreater(ok.survival(8) / ok.survival(7, 1, 0), 1e5)
        self.assertLess(bad.survival(8) / bad.survival(7, 1, 0), 1e5)

    def test_bad_settings_are_refused(self):
        with self.assertRaises(ValueError):
            funnel.Closure(1.0, 0.5)
        with self.assertRaises(ValueError):
            funnel.Closure(1.0, 10.0, circle_recovery=0.1, linear_leak=0.2)

    def test_binding_energy_ranges_come_from_reported_inputs(self):
        found = ledger.build(ledger.load_parameters())["binding_energy_knowledge"]
        low, high = found["designed_from_sequence_sigma_kcal"]
        self.assertAlmostEqual(low, 1.2533 * 0.18, places=9)             # best model, error as published
        self.assertAlmostEqual(high, 1.2533 * 1.07, places=9)            # standard model, error as published
        self.assertAlmostEqual(found["designed_from_sequence_adjusted_sigma_kcal"][0], 0.238, places=3)
        self.assertAlmostEqual(found["designed_from_sequence_adjusted_sigma_kcal"][1], 1.090, places=3)
        self.assertEqual(found["measured_sigma_kcal"], 0.14)             # a standard error already: no conversion
        self.assertAlmostEqual(found["between_syntheses_sigma_kcal"], 0.113, places=3)
        self.assertAlmostEqual(found["one_synthesis_sigma_kcal"], 0.113 / math.sqrt(2), places=3)
        self.assertLess(found["between_syntheses_sigma_kcal"], found["measured_sigma_kcal"])
        self.assertEqual(found["inputs"]["binding_energy_prediction_error_kcal"], "reported")

    def test_odds_enrichment_matches_posterior_over_prior_odds(self):
        prior_target, decoys = 1e-6, [(0.7, 1e-4), (0.3 - 1e-6, 2e-3)]
        target = 0.2
        post_target = prior_target * target
        post_decoy = sum(f * s for f, s in decoys)
        direct = (post_target / post_decoy) / (prior_target / sum(f for f, _ in decoys))
        self.assertAlmostEqual(funnel.odds_enrichment(target, decoys) / direct, 1.0, places=12)


class SearchBudget(unittest.TestCase):
    def test_replicas_in_ten_millilitres_at_one_micromolar(self):
        self.assertAlmostEqual(funnel.replicas(1e-6, 0.01) / 6.02214076e15, 1.0, places=12)

    def test_bits_is_the_smaller_of_the_two_bounds_and_they_hold(self):
        out = funnel.resolvable_bits(6e15, 0.2, 1e4, 1e9, 1e-3)
        self.assertEqual(out["bits"], min(out["molecule_bits"], out["read_bits"]))
        need = math.log(1e3)
        prior = 2.0 ** -out["read_bits"]
        odds = 1e4 * prior / (1 - prior)
        self.assertAlmostEqual(1e9 * odds / (1 + odds) / need, 1.0, places=6)
        self.assertAlmostEqual(6e15 * 2.0 ** -out["molecule_bits"] * 0.2 / need, 1.0, places=9)

    def test_more_reads_or_enrichment_never_lose_bits(self):
        a = funnel.resolvable_bits(6e15, 0.2, 1e3, 5e4)["bits"]
        self.assertGreaterEqual(funnel.resolvable_bits(6e15, 0.2, 1e3, 1e9)["bits"], a)
        self.assertGreaterEqual(funnel.resolvable_bits(6e15, 0.2, 1e5, 5e4)["bits"], a)

    def test_digital_seconds(self):
        self.assertAlmostEqual(funnel.digital_seconds(10, 2.0, 1024.0), 2.0, places=12)


class Ledger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ledger.load_parameters()
        cls.result = ledger.build(cls.data)

    def test_every_parameter_has_a_status_and_a_source(self):
        for name, entry in self.data["parameters"].items():
            self.assertIn(entry["status"], ledger.STATUSES, name)
            self.assertTrue(entry["source"].strip(), name)

    def test_a_missing_source_is_refused(self):
        broken = json.loads(json.dumps(self.data))
        broken["parameters"]["pod_gpus"]["source"] = ""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "parameters.json"
            path.write_text(json.dumps(broken))
            with self.assertRaises(ValueError):
                ledger.load_parameters(path)

    def test_build_is_deterministic(self):
        again = ledger.build(ledger.load_parameters())
        self.assertEqual(json.dumps(self.result, sort_keys=True), json.dumps(again, sort_keys=True))

    def test_raw_rate_headline(self):
        raw = self.result["raw_rate"]
        self.assertAlmostEqual(raw["tube_replicas"] / 6.02214076e15, 1.0, places=9)
        self.assertLess(raw["tube_over_pod_extrapolated"][1], 1.0)      # behind a newer pod even at 1 Hz
        self.assertLess(raw["tube_over_pod_measured_basis"][0], 1.0)
        self.assertGreater(raw["tube_over_pod_measured_basis"][1], 1.0)  # ahead only of the 2013 spin-glass rate

    def test_frustrated_ising_row(self):
        row = self.result["tasks"]["ising_equilibrium_scaffold"]
        self.assertAlmostEqual(row["adjacent_enrichment_cap_at_yield_floor"], math.exp(0.1), places=12)
        # One pass against a uniformly random pool, by hand: exp(-2) / ((1 + exp(-0.1)) / 2) ** 128.
        by_hand = math.exp(-2) / ((1 + math.exp(-0.1)) / 2) ** 128
        self.assertAlmostEqual(row["pool_enrichment_at_yield_floor"] / by_hand, 1.0, places=12)
        self.assertAlmostEqual(row["usable_bits_by_read_depth"][1], math.log2(by_hand * (1e9 - math.log(1e3)) / math.log(1e3)), places=9)
        self.assertLess(row["usable_bits_by_read_depth"][1], row["usable_bits_if_survivors_are_copied"])
        self.assertAlmostEqual(row["usable_bits_if_survivors_are_copied"], math.log2(6.02214076e15 * math.exp(-2) / math.log(1e3)), places=9)
        self.assertLess(row["pod_seconds_to_match_usable_bits"][1], 60.0)

    def test_ising_decision_arithmetic(self):
        decision = self.result["tasks"]["ising_equilibrium_scaffold"]["decision"]
        search, sampling = decision["ground_state_search"], decision["sampling"]
        # Dearest digital instance over cheapest chemistry run: 93.8 s at 0.1 USD per core-hour, against 150 USD.
        self.assertAlmostEqual(search["factor_one_instance_per_run"], 93.8 * 0.1 / 3600 / 150, places=12)
        self.assertFalse(search["survives_one_instance_per_run"])
        self.assertIn("larger sizes are not measured", search["survives_pooled"])
        self.assertAlmostEqual(search["core_years_per_instance_for_a_ten_fold_win_one_instance_per_run"], 15000 / 8766, places=9)
        # Study B1 at matched size. Pooled bounds are at one read an instance, the end that favours chemistry.
        sizes = search["matched_size"]
        self.assertEqual(sorted(map(int, sizes)), [16, 24, 32, 48, 64, 96, 128, 145])
        self.assertTrue(all(row["proven"] == row["instances"] for row in sizes.values()))
        self.assertEqual(search["instances_one_run_can_read_out"], 1e9)
        self.assertAlmostEqual(search["instances_one_run_can_read_out_at_stated_miss_probability"], (1e9 - math.log(1e3)) / math.log(1e3), places=3)
        for n, row in sizes.items():
            seconds = row["solver_seconds"][1]
            self.assertAlmostEqual(row["factor_bound_from_read_count"], seconds * 0.1 / 3600.0 / (250.0 / 1e9), places=9)
            self.assertAlmostEqual(row["factor_bound_from_read_count"] / row["factor_bound_from_read_count_at_stated_miss_probability"], math.log(1e3), places=6)
            # An instance's own species, two an edge and two edges a spin, one base each at 1e-5 USD a base.
            self.assertEqual(row["bridge_species_per_instance"], 4 * int(n))
            self.assertAlmostEqual(row["factor_bound_if_species_are_made_new"], seconds * 0.1 / 3600.0 / (4 * int(n) * 1e-5), places=9)
            self.assertAlmostEqual(row["largest_usd_per_species_for_a_ten_fold_win"], seconds * 0.1 / 3600.0 / 10.0 / (4 * int(n)), places=15)
            self.assertLess(row["factor_bound_if_species_are_made_new"], 10.0)
        # Read count alone stops 32 spins and below, and no more than that.
        self.assertAlmostEqual(sizes["32"]["factor_bound_from_read_count"], 7.99, places=2)
        self.assertAlmostEqual(sizes["48"]["factor_bound_from_read_count"], 19.1, places=1)
        self.assertAlmostEqual(sizes["64"]["factor_bound_from_read_count"], 52.8, places=1)
        self.assertAlmostEqual(sizes["64"]["factor_bound_from_read_count_at_stated_miss_probability"], 7.64, places=2)
        for n in ("16", "24", "32"):
            self.assertEqual(sizes[n]["reading"], "stops on read count alone")
        for n in ("48", "64", "96", "128", "145"):
            self.assertIn("open if a made set is dosed again", sizes[n]["reading"])
        low, high = sizes["64"]["factor_one_pass_pooled"]
        self.assertAlmostEqual(low, 0.265, places=2)
        self.assertAlmostEqual(high, 1.04, places=2)
        self.assertIn("one pass stops;", sizes["64"]["reading"])
        self.assertEqual(sizes["96"]["pooled_instances_known"], 3)
        self.assertLess(sizes["96"]["factor_one_pass_pooled"][1], 10.0)
        self.assertIsNone(sizes["128"]["prior_bits"])
        # Study B4: a proven bound on one pass where the whole sum does not fit, restated at one read an instance.
        self.assertEqual([sizes[n]["one_pass_instances_covered"] for n in ("16", "24", "32", "48", "64", "96", "128", "145")], [5, 5, 5, 5, 5, 5, 10, 10])
        self.assertAlmostEqual(sizes["96"]["factor_one_pass_pooled_at_most"], 0.5314 * math.log(1e3), places=2)
        self.assertAlmostEqual(sizes["128"]["factor_one_pass_pooled_at_most"], 0.1469 * math.log(1e3), places=2)
        self.assertLess(sizes["145"]["factor_one_pass_pooled_at_most"], 10.0)
        for n in ("64", "96", "128", "145"):
            self.assertIn("one pass stops;", sizes[n]["reading"])
        # 48 spins, the instance with the largest share: 1e9 reads at 0.8 bits after the pass, 0.1672 s for the solver, 250 USD a run.
        self.assertAlmostEqual(sizes["48"]["factor_one_pass_pooled"][1], 0.1672 * 0.1 / 3600.0 / (250.0 / (1e9 * 2.0 ** -0.8)), places=1)
        self.assertGreaterEqual(sizes["48"]["factor_one_pass_pooled"][1], 10.0)
        self.assertEqual(sizes["48"]["one_pass_instances_at_or_over_ten"], 1)
        self.assertIn("one pass reaches ten on 1 of 5 instances; one pass and copied survivors: stops if species are made new", sizes["48"]["reading"])
        self.assertAlmostEqual(sizes["32"]["factor_one_pass_pooled"][1], 7.05, places=1)
        self.assertTrue(all(sizes[n]["one_pass_instances_at_or_over_ten"] == 0 for n in ("16", "24", "32", "64", "96")))
        self.assertEqual(ledger.load_bound_study()["inputs"]["reads_per_instance"], math.log(1e3))
        self.assertAlmostEqual(sizes["145"]["factor_bound_if_species_are_made_new"], 2.71, places=2)
        self.assertFalse(search["survives_pooled_if_species_are_made_new"])
        best = search["best_single_pass_on_a_uniform_pool"]
        self.assertAlmostEqual(best["bits"], 44.9, places=1)
        self.assertLess(best["bits"], search["bits_a_uniform_pool_needs"])
        self.assertGreater(best["bits"], self.result["tasks"]["ising_equilibrium_scaffold"]["usable_bits_by_read_depth"][1])
        # Sampling: 250 USD over 1e9 reads against 640,000 flips at 16 USD per GPU-hour and 33.5 ps a flip.
        self.assertAlmostEqual(sampling["chemistry_usd_per_sample"], 2.5e-7, places=15)
        self.assertAlmostEqual(sampling["factor"], 640000 * 16 / 3600 * 33.5e-12 / 2.5e-7, places=9)
        self.assertFalse(sampling["survives"])
        self.assertAlmostEqual(sampling["factor_against_exact_sampler"]["64"], 0.0054, places=4)
        self.assertAlmostEqual(sampling["factor_against_exact_sampler"]["96"], 0.0101, places=4)
        self.assertEqual(sampling["exact_sampler_fits"]["128"], [0, 10])
        # At the win threshold a molecule at one event a second needs that many seconds for one sample.
        days = sampling["chemistry_days_per_sample_at_the_win_threshold"]
        self.assertAlmostEqual(days[0], sampling["flips_per_independent_sample_for_a_ten_fold_win"] / 86400.0, places=6)
        self.assertAlmostEqual(days[1], 10.0 * days[0], places=6)
        self.assertGreater(days[0], 190.0)
        per_site = sampling["chemistry_days_per_sample_if_every_site_flips_at_that_rate"]
        self.assertAlmostEqual(per_site["64"], days[0] / 64, places=9)
        self.assertAlmostEqual(per_site["145"], days[0] / 145, places=9)

    def test_native_rounds_state_what_copying_buys(self):
        rounds = self.result["tasks"]["native_free_energy_selection"]["rounds"]
        self.assertAlmostEqual(rounds[1]["molecule_bits_without_copying"], 45.0, places=1)
        self.assertAlmostEqual(rounds[2]["molecule_bits_without_copying"], 42.7, places=1)
        self.assertLess(rounds[2]["molecule_bits_without_copying"], rounds[2]["molecule_bits"])

    def test_every_row_names_the_inputs_its_numbers_use(self):
        tasks = self.result["tasks"]
        for name in ("ising_equilibrium_scaffold", "zero_defect_constraint_problem", "native_free_energy_selection"):
            for needed in ("tube_volume_litre", "scaffold_concentration_molar", "miss_probability", "reads"):
                self.assertIn(needed, tasks[name]["inputs"], name)
        self.assertIn("frustrated_example_edges", tasks["ising_equilibrium_scaffold"]["inputs"])
        self.assertIn("circle_recovery", tasks["zero_defect_constraint_problem"]["inputs"])
        self.assertIn("bench_target_yield", tasks["native_free_energy_selection"]["inputs"])

    def test_constraint_row_stops_on_read_count(self):
        decision = self.result["tasks"]["zero_defect_constraint_problem"]["decision"]
        cells = decision["cells"]
        self.assertEqual([(cell["variables"], cell["clauses_per_variable"]) for cell in cells], [(30, 3.5), (30, 4.26), (50, 3.5), (50, 4.26), (80, 3.5), (80, 4.26)])
        self.assertTrue(all(cell["decided"] == cell["instances"] == 20 for cell in cells))
        # At one read an instance, 250 USD over 1e9 instances is 2.5e-7 USD each; ten times that at 0.1 USD a core-hour is 0.09 core-seconds.
        self.assertAlmostEqual(decision["core_seconds_per_instance_for_a_ten_fold_win_at_the_read_count_bound"], 0.09, places=9)
        self.assertAlmostEqual(max(cell["factor_bound_from_read_count"] for cell in cells), 0.90, places=2)
        self.assertFalse(decision["survives"])
        self.assertEqual(decision["instances_with_no_solution"], [28, 120])
        self.assertIn("Stops on read count alone", decision["reading"])
        self.assertIn("sat_baseline_study_instances", self.result["tasks"]["zero_defect_constraint_problem"]["inputs"])

    def test_pooled_cross_talk_limits(self):
        search = self.result["tasks"]["ising_equilibrium_scaffold"]["decision"]["ground_state_search"]
        rows = {(row["spins"], row["largest_magnitude"]): row for row in search["pooled_crosstalk"]}
        self.assertEqual(sorted(rows), [(48, 1.2), (64, 1.2), (96, 1.2), (128, 0.98), (128, 1.2), (145, 0.98), (145, 1.2)])
        # Largest foreign load at |J| = 1.2 and K2 = 100: sqrt(100 / (exp(2.4) - 1)) - 2.
        top = math.sqrt(100.0 / math.expm1(2.4)) - 2.0
        limit = ledger.pooled_crosstalk_limit(100.0, 0.5, 1.2)
        self.assertAlmostEqual(limit["largest_foreign_load"], top, places=12)
        self.assertAlmostEqual(top, 1.1586, places=3)
        self.assertAlmostEqual(limit["with_filler"], top / 4.0, places=12)
        self.assertGreater(limit["without_filler"], limit["with_filler"])
        # 64 spins: a ten-fold win needs 1.89e8 instances, which one read an instance allows.
        self.assertTrue(rows[(64, 1.2)]["within_read_count"])
        self.assertAlmostEqual(rows[(64, 1.2)]["largest_crosstalk"]["filler"] / 1.19e-11, 1.0, places=2)
        self.assertEqual(rows[(64, 1.2)]["instances_that_fit_at_assumed_crosstalk"], {"filler": 2, "no_filler": 14})
        # 96 spins by hand: 2500 USD over 5.28 s at 0.1 USD a core-hour is 1.70e7 instances of 192 edges.
        needed = 2500.0 / (rows[(96, 1.2)]["worst_solver_seconds"] * 0.1 / 3600.0)
        self.assertAlmostEqual(rows[(96, 1.2)]["instances_a_ten_fold_win_needs_in_one_run"], needed, places=3)
        self.assertAlmostEqual(rows[(96, 1.2)]["largest_crosstalk"]["filler"], top / 4.0 / (needed * 192), places=18)
        self.assertAlmostEqual(rows[(96, 1.2)]["largest_crosstalk"]["filler"] / 8.85e-11, 1.0, places=2)
        self.assertAlmostEqual(rows[(96, 1.2)]["largest_crosstalk"]["no_filler"] / 5.74e-10, 1.0, places=2)
        # Every limit is at least four orders of magnitude below the assumed cross-talk.
        assumed = self.data["parameters"]["crosstalk_per_species"]["value"]
        for row in rows.values():
            if row["within_read_count"]:
                self.assertLess(row["largest_crosstalk"]["no_filler"], assumed * 1e-4)

    def test_stated_discrimination_cannot_meet_the_proposed_threshold(self):
        closure = self.result["closure_frontier"]
        self.assertLess(closure["best_single_pass_at_stated_discrimination"], closure["proposed_enrichment_threshold"])
        self.assertGreaterEqual(closure["smallest_discrimination_meeting_threshold"], 1e5)

    def test_portable_ledger_check_is_limited_to_derived_values(self):
        def report(x, cost=1.0):
            return {"closure_frontier": {"rows": [{"enrichment_vs_one_mismatch": x}]}, "cost": cost}

        saved = json.dumps(report(1.0), indent=2, sort_keys=True) + "\n"
        self.assertTrue(ledger.current_json(saved, report(1.0 + 2 * math.ulp(1.0))))
        self.assertFalse(ledger.current_json(saved, report(1.0 + 3 * math.ulp(1.0))))
        self.assertFalse(ledger.current_json(saved, report(1.0, 1.0 + math.ulp(1.0))))
        self.assertFalse(ledger.current_json(saved, report(1)))
        self.assertFalse(ledger.current_json(saved[:-1], report(1.0)))
        self.assertFalse(ledger.current_json("{}", report(1.0)))

    def test_written_results_are_current(self):
        self.assertEqual(ledger.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
