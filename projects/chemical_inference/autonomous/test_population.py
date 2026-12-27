"""Exact small-instance checks for the independent population development audit."""

from itertools import combinations, product
from math import log
import random
import unittest

if __package__:
    from . import population
else:
    import population


class ScriptedRandom:
    def __init__(self, values=(), jitters=()):
        self.values = iter(values)
        self.jitters = iter(jitters)

    def randrange(self, stop):
        return 0

    def random(self):
        return next(self.values)

    def gauss(self, mean, sd):
        return next(self.jitters)


class PopulationTest(unittest.TestCase):
    def test_learning_and_exact_digital_optimum(self):
        weights = population.fit_score()
        self.assertEqual(weights, population.Score(2, 3))
        for n in range(1, 6):
            states = list(product((0, 1), repeat=n))
            for observed in states:
                wanted = max(weights.whole(observed, state) for state in states)
                returned, candidate = population.exact_map(weights, observed)
                self.assertEqual(returned, wanted)
                self.assertEqual(weights.whole(observed, candidate), wanted)
        optimum, ledger = population.digital(weights, (0, 1, 0))
        self.assertEqual(optimum, 10)
        self.assertEqual((ledger.dp_terms, ledger.dp_comparisons, ledger.dp_backtrack_edges), (14, 5, 2))
        self.assertEqual((ledger.crossings, ledger.boundary_phases, ledger.bits), (2, 2, 7))
        self.assertEqual(ledger.verifier_terms, 5)

    def test_heat_bath_and_update_error_on_one_bit(self):
        score = population.Score(2, 3)
        settings = population.Settings(beta=log(2), update_error=0.25)
        founder = population.Endpoint((0,), 0, 0)
        # P(clean one)=0.8. An update error flips that choice with probability 0.25.
        for draw, error_draw, expected in (
            (0.79, 0.26, 1), (0.81, 0.26, 0), (0.79, 0.24, 0), (0.81, 0.24, 1),
        ):
            rng = ScriptedRandom((draw, error_draw))
            endpoint, terms = population.advance(score, (1,), founder, 1, settings, rng)
            self.assertEqual(endpoint, population.Endpoint((expected,), 2 * expected, 0))
            self.assertEqual(terms, 2)

    def test_local_score_deltas_and_shared_generation_work(self):
        score = population.fit_score()
        observed = (0, 1, 0, 1)
        endpoints, ledger = population.grow(
            score, observed, population.Settings(families=3, children=4, updates=7, shared_updates=2),
            random.Random(1),
        )
        self.assertEqual(len(endpoints), 12)
        self.assertEqual(ledger.local_updates, 3 * 2 + 12 * 5)
        self.assertEqual((ledger.founder_bits, ledger.clone_bits), (12, 48))
        self.assertEqual(ledger.founder_score_terms, 21)
        for endpoint in endpoints:
            self.assertEqual(endpoint.score, score.whole(observed, endpoint.bits))

    def test_correlation_reports_family_and_cross_family_collisions(self):
        endpoints = [
            population.Endpoint((0,), 0, 0), population.Endpoint((0,), 0, 0),
            population.Endpoint((1,), 1, 1), population.Endpoint((0,), 0, 1),
        ]
        self.assertEqual(population.collision_rates(endpoints), (0.5, 0.5))
        fully_cloned = population.Settings(families=3, children=4, updates=5, shared_updates=5)
        endpoints, _ = population.grow(population.fit_score(), (0, 1, 0, 1), fully_cloned, random.Random(2))
        self.assertEqual(population.collision_rates(endpoints)[0], 1.0)
        self.assertEqual(population.collision_rates([]), (0.0, 0.0))

    def test_random_read_probability_matches_explicit_slot_combinations(self):
        for total in range(8):
            for useful in range(total + 1):
                for cap in range(9):
                    samples = list(combinations(range(total), min(cap, total)))
                    hits = sum(any(slot < useful for slot in sample) for sample in samples)
                    self.assertAlmostEqual(population.random_hit(total, useful, cap), hits / len(samples))
        self.assertAlmostEqual(population.random_hit(6, 2, 2), 0.6)

    def test_perfect_clone_survival_matches_exhaustive_probability(self):
        # Two founder bits have p=1/2 of being useful. All six fair binary
        # events (founders, then four independent survival events) are equiprobable.
        draws = list(product((0, 1), repeat=6))
        hits = sum(
            (a and (s0 or s1)) or (b and (s2 or s3)) for a, b, s0, s1, s2, s3 in draws
        )
        self.assertAlmostEqual(population.clone_ideal_hit(2, 2, 0.5, 0.5, 1), hits / len(draws))
        self.assertEqual(hits / len(draws), 39 / 64)
        self.assertGreater(population.clone_ideal_hit(4, 1, 0.5, 0.5, 1), hits / len(draws))
        self.assertEqual(population.clone_ideal_hit(2, 2, 0.5, 1, 0), 0)
        self.assertEqual(population.clone_ideal_hit(2, 2, 0.5, 0, 2), 0)
        rare_hit = population.clone_ideal_hit(10**9, 1, 1e-20, 0.5, 1)
        self.assertAlmostEqual(rare_hit / 5e-12, 1)

    def test_selection_mistakes_and_population_oracle(self):
        best = population.Endpoint((1,), 2, 0)
        poor = population.Endpoint((0,), 0, 1)
        candidates = [best, poor]
        settings = population.Settings(read_cap=1)
        ideal = population.select(candidates, settings, "ideal", ScriptedRandom())
        biased = population.select(candidates, settings, "biased", ScriptedRandom(jitters=(-2, 2)))
        uniform = population.select(list(reversed(candidates)), settings, "random", ScriptedRandom())
        self.assertEqual(ideal, ([best], 2, 1, 0))
        self.assertEqual(biased, ([poor], 2, 1, 0))
        self.assertEqual(uniform, ([poor], 0, 0, 1))

    def test_duplicate_payloads_paid_even_with_verifier_cache(self):
        score = population.Score(2, 3)
        duplicates = [population.Endpoint((1,), 2, 0)] * 4
        ledger = population.Ledger(common_bits=3, write_bits=1, read_header_bits=2)
        result = population.readout(
            score, (1,), duplicates, population.Settings(read_cap=3, read_error=0),
            "ideal", ledger, random.Random(1), random.Random(2),
        )
        self.assertEqual((result.best_score, result.best_selected_score), (2, 2))
        self.assertEqual(result.candidate, (1,))
        self.assertEqual((result.ledger.read_records, result.unique_selected), (3, 1))
        self.assertEqual((result.ledger.verified_records, result.ledger.verifier_terms), (1, 1))
        self.assertEqual((result.ledger.crossings, result.ledger.boundary_phases, result.ledger.bits), (7, 4, 9))
        self.assertEqual(result.ledger.selector_comparisons, 6)

    def test_read_noise_can_lose_or_rescue_candidates(self):
        score = population.Score(2, 3)
        settings = population.Settings(read_cap=1, read_error=1)
        for bit in (0, 1):
            result = population.readout(
                score, (1,), [population.Endpoint((bit,), 2 * bit, 0)], settings, "ideal", population.Ledger(),
                random.Random(1), random.Random(2),
            )
            self.assertEqual(result.best_selected_score, 2 * bit)
            self.assertEqual(result.best_score, 2 * (1 - bit))
            self.assertEqual(score.whole((1,), result.candidate), result.best_score)
        self.assertEqual(population.noisy_hit_upper(0, 1, 1, 1), 1)
        self.assertAlmostEqual(population.noisy_hit_upper(0, 2, 2, 0.1), 1 - 0.9 ** 4)
        self.assertEqual(population.noisy_hit_upper(0.4, 2, 2, 0), 0.4)

    def test_empty_reads_still_charge_write_and_terminal_header(self):
        settings = population.Settings(families=1, children=1, updates=0, shared_updates=0, survival=0)
        result = population.audit(settings, seeds=1, gap=0)
        self.assertEqual(result["population_mean"]["surviving"], 0)
        for mode in ("ideal", "random", "biased"):
            row = result["rows"][mode]
            self.assertEqual(row["counts"]["useful"], 0)
            self.assertEqual(row["ledger_mean"]["crossings"], 4)
            self.assertEqual(row["ledger_mean"]["bits"], 74)
            self.assertIsNone(row["mean_regret_when_returned"])
        self.assertEqual(result["rows"]["digital"]["counts"]["useful"], 4)

    def test_paired_clean_ideal_and_clean_bias_agree(self):
        settings = population.Settings(
            families=2, children=3, updates=5, shared_updates=2, selector_sd=0, read_error=0,
        )
        result = population.audit(settings, seeds=2, gap=3)
        rows = result["rows"]
        self.assertEqual(rows["ideal"], rows["biased"])
        self.assertEqual(
            rows["ideal"]["counts"]["useful"] / result["attempts"],
            result["population_mean"]["ideal_clean_hit"],
        )
        self.assertLessEqual(rows["random"]["counts"]["useful"], rows["ideal"]["counts"]["useful"])
        self.assertEqual(
            sum(case["useful"]["biased"] for case in result["cases"].values()),
            rows["biased"]["counts"]["useful"],
        )

    def test_budget_charges_failures_and_uses_strict_inequality(self):
        self.assertEqual(population.generation_budget(0.5, 1.0, 10, 6), -1)
        self.assertEqual(population.generation_budget(0.5, 1.0, 10, 5), 0)
        self.assertEqual(population.generation_budget(0.5, 0.75, 12, 3), 5)
        with self.assertRaises(ValueError):
            population.generation_budget(1.0, 0.0, 1, 0)


if __name__ == "__main__":
    unittest.main()
