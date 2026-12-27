"""Scorer checks run from the chemical_inference project root."""

from collections import Counter
from types import SimpleNamespace
import unittest

from autonomous import layout_score as scoring


def observation(full, top, left, height, width):
    hidden = {(top + row) * scoring.COLS + left + col
              for row in range(height) for col in range(width)}
    return "".join("?" if i in hidden else bit for i, bit in enumerate(full))


class LayoutScoreTest(unittest.TestCase):
    def setUp(self):
        self.truth = "01" * 64
        self.observed = observation(self.truth, 2, 6, 3, 4)
        self.mask = scoring.Mask.from_observed(self.observed)

    def test_masks_must_be_contiguous_rectangles(self):
        broken = self.observed.replace("?", "0", 1)
        broken = "?" + broken[1:]
        with self.assertRaisesRegex(ValueError, "rectangular"):
            scoring.masked(broken)
        large = scoring.Mask.from_observed(observation(self.truth, 1, 4, 5, 8))
        self.assertEqual((large.size, len(large.hidden), large.known_bits.bit_count()), ("large", 40, 88))

    def test_learned_arms_can_reconstruct_training_pattern(self):
        states = scoring.fit_controls([self.truth, self.truth], [self.mask])
        for name in scoring.CONTROLS:
            with self.subTest(name=name):
                candidate = scoring.control(name, self.observed, self.mask, states)
                self.assertTrue(scoring.check(lambda *_: 2, None, self.observed, candidate)["valid"])
                if name in ("local", "local_balanced", "train_analog", "copy"):
                    self.assertEqual(candidate, self.truth)

    def test_invalid_observations_do_not_call_objective(self):
        def forbidden(*args):
            self.fail("objective called for invalid output")
        wrong = "1" + self.truth[1:]
        invalid = scoring.check(forbidden, None, self.observed, wrong)
        self.assertTrue(invalid["formed"])
        self.assertFalse(invalid["valid"])
        self.assertEqual(invalid["observed_correct"], 115)
        outcome = scoring.offline_score(invalid, wrong, self.truth, self.mask)
        self.assertTrue(outcome["hidden_exact"])
        self.assertFalse(outcome["useful"])
        self.assertFalse(scoring.check(forbidden, None, self.observed, "x")["formed"])

    def test_hidden_balanced_accuracy_does_not_reward_majority_alone(self):
        candidate = self.observed.replace("?", "0")
        check = scoring.check(lambda *_: 8.0, None, self.observed, candidate)
        result = scoring.offline_score(check, candidate, self.truth, self.mask)
        self.assertEqual((result["hidden_accuracy"], result["balanced_accuracy"]), (0.5, 0.5))
        new_truth = self.observed.replace("?", "0")
        self.assertTrue(scoring.offline_score(check, candidate, new_truth, self.mask)["useful"])

    def test_objective_check_uses_candidate_and_observation_only(self):
        seen = []
        def objective(model, candidate):
            seen.append((model, candidate))
            return 7
        model = object()
        check = scoring.check(objective, model, self.observed, self.truth)
        self.assertEqual(seen, [(model, self.truth)])
        self.assertEqual(check["score"], 7)
        hypotheses = [
            scoring.offline_score(check, self.truth, truth, self.mask)["useful"]
            for truth in (self.truth, self.observed.replace("?", "1"))
        ]
        self.assertEqual(hypotheses, [True, False])

    def test_challenge_decoys_are_distinct_and_preserve_known_bits(self):
        decoys = scoring.challenge_cases(self.mask, [self.truth, self.truth], 0)
        self.assertEqual(len(decoys), 3)
        self.assertEqual([sum(a != b for a, b in zip(self.truth, decoy)) for decoy in decoys], [0, 1, 4])
        self.assertTrue(all(scoring.check(lambda *_: 1, None, self.observed, decoy)["valid"]
                            for decoy in decoys))

    def test_challenge_handles_ties_and_repeated_reads(self):
        candidates = [
            {"valid": True, "useful": True, "score": 1},
            {"valid": True, "useful": False, "score": 1},
            {"valid": True, "useful": False, "score": 0},
        ]
        result = scoring.challenge_scores(candidates)
        self.assertEqual(result["pairs"], 2)
        self.assertEqual(result["auc_points"] / result["pairs"], 0.75)
        self.assertEqual(result["caps"]["1"]["score_ranked_probability"], 0.5)
        self.assertEqual(result["caps"]["4"]["score_ranked_probability"], 1)
        self.assertAlmostEqual(result["caps"]["1"]["random_without_replacement_probability"], 1 / 3)
        empty = scoring.challenge_scores([])
        self.assertEqual(empty["caps"]["4"]["score_ranked_probability"], 0)

    def test_small_audit_can_detect_bad_solver(self):
        solution = self.observed.replace("?", "1")
        def objective(model, candidate):
            return candidate.count("1")
        bad = scoring.check(objective, None, self.observed, self.truth)
        good = scoring.check(objective, None, self.observed, solution)
        self.assertFalse(scoring.audit_exact(objective, None, self.observed, self.mask, bad)["objective_optimal"])
        audit = scoring.audit_exact(objective, None, self.observed, self.mask, good)
        self.assertTrue(audit["objective_optimal"])
        self.assertEqual(audit["candidates"], 4096)

    def test_reference_patch_score_and_row_audit(self):
        model = SimpleNamespace(patch_weights=tuple(value.bit_count() for value in range(16)))
        api = SimpleNamespace(SCORE_SCALE=1)
        fill = self.observed.replace("?", "1")
        score = scoring.patch_score(fill, model.patch_weights, api.SCORE_SCALE)
        self.assertEqual(scoring.patch_score("1" * 128, model.patch_weights, 1), 105 * 4)
        self.assertTrue(scoring.audit_large(api, model, self.observed, {"valid": True, "score": score})[
            "objective_optimal"])

    def test_evaluation_counterfactuals_keep_predictions_and_objective_scores(self):
        observed = observation(self.truth, 1, 4, 5, 8)
        mask = scoring.Mask.from_observed(observed)
        seen = []
        def solve(model, query):
            seen.append(query)
            return query.replace("?", "1")
        api = SimpleNamespace(solve=solve, score=lambda model, candidate: candidate.count("1"))
        trained = scoring.fit_controls([self.truth], [mask])
        masks = {mask.hidden: mask}
        alternate = observed.replace("?", "1")
        left, _ = scoring.evaluate([("fixture", observed, self.truth)], api, None, trained, masks)
        right, _ = scoring.evaluate([("fixture", observed, alternate)], api, None, trained, masks)
        for arm in scoring.METHODS:
            for key in ("score", "hidden_bits", "valid"):
                self.assertEqual(left[0]["arms"][arm][key], right[0]["arms"][arm][key])
        self.assertEqual(set(seen), {observed})
        self.assertFalse(left[0]["arms"]["solve"]["useful"])
        self.assertTrue(right[0]["arms"]["solve"]["useful"])

    def test_fitted_fingerprint_is_order_independent_and_sensitive(self):
        left = Counter({("x", 1): 2, ("y", 0): 3})
        right = Counter({("y", 0): 3, ("x", 1): 2})
        self.assertEqual(scoring.digest(scoring.canonical(left)), scoring.digest(scoring.canonical(right)))
        right["x", 1] += 1
        self.assertNotEqual(scoring.digest(scoring.canonical(left)), scoring.digest(scoring.canonical(right)))

    def test_input_overlap_audit_preserves_multiplicities(self):
        large = observation(self.truth, 1, 4, 5, 8)
        evaluation = [("fixture", self.observed, self.truth), ("fixture", large, self.truth)]
        audit = scoring.input_audit([self.truth, self.truth], evaluation * 2)
        self.assertEqual(audit["train_duplicate_rows"], 1)
        self.assertEqual(audit["evaluation_with_train_truth_overlap"], 4)
        self.assertEqual(audit["distinct_eval_family_truth_pairs"], 1)
        self.assertTrue(audit["paired_mask_truth_multiplicities_match"])


if __name__ == "__main__":
    unittest.main()
