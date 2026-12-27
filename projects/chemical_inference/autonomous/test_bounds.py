"""Small synthetic controls for the independent verification math."""

import unittest
from dataclasses import replace

if __package__:
    from .bounds import CycleCost, VerifiedCycle, break_even_budget, chain_yield, tree_yield
else:
    from bounds import CycleCost, VerifiedCycle, break_even_budget, chain_yield, tree_yield


class VerificationTests(unittest.TestCase):
    def test_chain_multiplies_nonstationary_conditional_rates(self):
        result = chain_yield([0.8, 0.25, 0.5])
        self.assertEqual(result.survival, (0.8, 0.2, 0.1))
        self.assertAlmostEqual(result.expected_accepted, 1.1)
        self.assertAlmostEqual(result.expected_verified(), 2.1)
        self.assertAlmostEqual(result.expected_verified(fallback=0), 1.2)
        self.assertAlmostEqual(result.expected_verified(bonus=0), 2.0)
        self.assertAlmostEqual(result.expected_verified(fallback=0.5, bonus=0.25), 1.575)

    def test_repeating_a_deterministic_path_never_multiplies_coverage(self):
        probabilities = {((), "a"): 1.0, ((), "c"): 0.0, (("a",), "b"): 1.0}

        def target(prefix, token):
            return probabilities[prefix, token]

        one_path = tree_yield([("a", "b")], target)
        duplicated = tree_yield([("a", "b")] * 4 + [("a",), ("c", "d")], target)
        self.assertEqual(duplicated, one_path)
        self.assertEqual(duplicated.survival, (1.0, 1.0))
        self.assertEqual(duplicated.expected_verified(), 3.0)
        self.assertEqual(duplicated.expected_verified(bonus=0), 2.0)

    def test_branch_coverage_uses_conditional_target_mass_at_each_prefix(self):
        probabilities = {
            ((), "a"): 0.6,
            ((), "b"): 0.3,
            (("a",), "x"): 0.5,
            (("a",), "z"): 0.25,
        }
        calls = []

        def target(prefix, token):
            calls.append((prefix, token))
            return probabilities[prefix, token]

        result = tree_yield([("a", "x"), ("a", "x"), ("a", "z"), ("b",)], target)
        self.assertCountEqual(calls, probabilities.keys())
        self.assertAlmostEqual(result.survival[0], 0.9)
        self.assertAlmostEqual(result.survival[1], 0.45)
        self.assertAlmostEqual(result.leaf_probability, 0.75)
        self.assertAlmostEqual(result.miss_probability, 0.25)
        self.assertAlmostEqual(result.expected_verified(), 2.35)
        self.assertAlmostEqual(result.expected_verified(fallback=0), 2.10)
        self.assertAlmostEqual(result.expected_verified(bonus=0), 1.60)

    def test_total_miss_and_empty_tree_earn_one_target_token(self):
        miss = tree_yield([("a", "x")], lambda prefix, token: 0.0)
        self.assertEqual(miss.survival, (0.0, 0.0))
        self.assertEqual(miss, chain_yield([0.0, 1.0]))
        self.assertEqual(miss.expected_verified(), 1.0)
        self.assertEqual(miss.expected_verified(fallback=0), 0.0)

        def no_edges(prefix, token):
            self.fail("the empty tree should not query target edges")

        empty = tree_yield([], no_edges)
        self.assertEqual(empty, chain_yield([]))
        self.assertEqual(empty.expected_verified(), 1.0)

    def test_invalid_probabilities_are_rejected(self):
        with self.assertRaises(ValueError):
            chain_yield([float("nan")])
        with self.assertRaises(ValueError):
            chain_yield([1.0]).expected_verified(bonus=1.1)
        with self.assertRaisesRegex(ValueError, "sibling"):
            tree_yield([("a",), ("b",)], lambda prefix, token: 0.75)


class BreakEvenTests(unittest.TestCase):
    def setUp(self):
        self.yield_ = chain_yield([0.8, 0.25, 0.5])
        self.challenger = VerifiedCycle(
            expected_tokens=self.yield_.expected_verified(),
            cost=CycleCost(draft=4.25, boundary_in=0.75, boundary_out=1.25,
                           verification=3.0, correction=0.75, bonus=0.25),
        )
        self.digital = VerifiedCycle(
            expected_tokens=2.0,
            cost=CycleCost(draft=3.0, boundary_in=0.5, boundary_out=1.5,
                           verification=4.0, correction=0.75, bonus=0.25),
        )
        self.baseline = VerifiedCycle(
            expected_tokens=1.0,
            cost=CycleCost(draft=0.0, boundary_in=1.0, boundary_out=1.0,
                           verification=4.0, correction=0.0, bonus=0.0),
        )

    def budget(self, challenger):
        return break_even_budget(
            challenger=challenger, digital=self.digital, baseline=self.baseline,
        )

    def test_full_cost_ledger_against_both_rivals(self):
        budget = self.budget(self.challenger)
        self.assertAlmostEqual(self.challenger.cost.overhead, 6.0)
        self.assertAlmostEqual(budget.vs_digital, 4.5)
        self.assertAlmostEqual(budget.vs_baseline, 6.6)
        self.assertAlmostEqual(budget.max_draft_cost, 4.5)
        self.assertAlmostEqual(budget.slack, 0.25)

        tied = replace(self.challenger, cost=replace(self.challenger.cost, draft=4.5))
        self.assertAlmostEqual(self.budget(tied).slack, 0.0)
        self.assertAlmostEqual(tied.cost_per_token, self.digital.cost_per_token)

    def test_missing_either_terminal_credit_reverses_the_budget_result(self):
        for credit in ("fallback", "bonus"):
            with self.subTest(credit=credit):
                expected_tokens = self.yield_.expected_verified(**{credit: 0.0})
                undercount = replace(self.challenger, expected_tokens=expected_tokens)
                self.assertLess(self.budget(undercount).slack, 0.0)

    def test_baseline_can_rule_out_even_free_drafting(self):
        free_draft = replace(self.challenger, cost=replace(self.challenger.cost, draft=0.0))
        cheap_baseline = replace(self.baseline, cost=replace(self.baseline.cost, verification=0))
        budget = break_even_budget(
            challenger=free_draft, digital=self.digital, baseline=cheap_baseline,
        )
        self.assertAlmostEqual(budget.max_draft_cost, -1.8)
        self.assertLess(budget.slack, 0)

    def test_invalid_cost_or_cycle_yield_is_rejected(self):
        with self.assertRaises(ValueError):
            replace(self.challenger.cost, correction=-1)
        with self.assertRaises(ValueError):
            replace(self.challenger, expected_tokens=0)
