"""Contract checks using fakes and the small original trace fixture."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import unittest

import compare


def case(number, *, group="prose", output=None):
    return {
        "prompt": f"Prompt {number}",
        "group": group,
        "input": [number, 2],
        "anchor": 10,
        "top": list(range(10, 74)),
        "output": [2] * 65 if output is None else output,
    }


def dataset(*cases):
    return {"sha256": "a" * 64, "cases": list(cases)}


class Fake:
    def predict(self, train, case, k, size=64):
        assert all(set(row) == {"input", "anchor", "top", "output"} for row in train)
        assert set(case) == {"input", "anchor", "top"}
        return [[2]] * k

    def lookup(self, case, k):
        assert set(case) == {"input", "anchor", "top"}
        return [2] * k


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.train = dataset(case(100, output=[2] * 7), case(101, output=[]))
        self.evaluation = dataset(case(200))

    def test_exact_draft_bonus_does_not_count_anchor(self):
        row = compare.compare(self.train, self.evaluation, Fake())["64"]["per_prompt"][0]
        score = row["arms"]["position_specific_64"]
        self.assertEqual(score["accepted_draft_prefix"], 64)
        self.assertEqual(score["committed_with_target_token"], 65)
        self.assertEqual(score["target_token_kind"], "bonus")
        self.assertEqual(score["verification_positions"], dict.fromkeys(
            ("full_width", "submitted_path", "through_decision"), 65
        ))
        bits = score["logical_payload_bits"]
        self.assertEqual(bits["conditioning_ids"], (2 + 1 + 64) * 18)
        self.assertEqual(bits["draft_read_ids_and_count"], 64 * 18 + 7)
        self.assertEqual(bits["accepted_count_and_target_id_if_feedback"], 7 + 18)
        self.assertEqual(bits["palette_ids_and_row_counts_if_precomputed"], (18 + 7) * 64)
        self.assertEqual(bits["draft_read_palette_indices_and_count_if_precomputed"], 7)
        self.assertEqual(set(row["arms"]["fixed_prefill_copy_64"]["support_widths"]), {64})
        self.assertEqual(row["arms"]["target_only"]["verification_positions"]["submitted_path"], 1)

    def test_oracle_only_counts_contiguous_membership(self):
        def predict(train, case, k, size):
            return [[3, 2], [2], [3]] + [[2]] * (k - 3)

        fake = Fake()
        fake.predict = predict
        score = compare.compare(self.train, self.evaluation, fake)["32"]["per_prompt"][0]["arms"][
            "position_specific_32"
        ]
        self.assertEqual((score["accepted_draft_prefix"], score["support_oracle_prefix"]), (0, 2))
        self.assertEqual(score["support_hit_positions"][:4], [1, 2, 4, 5])
        self.assertEqual(score["target_token_kind"], "correction")

    def test_abstention_does_not_propose_after_first_empty_support(self):
        fake = Fake()
        fake.predict = lambda train, case, k, size: [[2], []] + [[2]] * (k - 2)
        fake.lookup = lambda case, k: []
        row = compare.compare(self.train, self.evaluation, fake)["32"]["per_prompt"][0]["arms"]
        score = row["position_specific_32"]
        self.assertEqual(score["draft_ids"], [2])
        self.assertEqual(score["verification_positions"]["submitted_path"], 2)
        self.assertEqual(score["target_token_kind"], "next_after_short_draft")
        self.assertEqual(row["digital_prompt_lookup"]["verification_positions"]["submitted_path"], 1)

    def test_rejects_out_of_contract_ranks_and_lookup(self):
        for make_support in (
            lambda k, size: [[2]] * (k - 1),
            lambda k, size: [[2, 2]] * k,
            lambda k, size: [[True]] * k,
            lambda k, size: [[-2]] * k,
            lambda k, size: [[compare.VOCABULARY_SIZE]] * k,
            lambda k, size: [list(range(size + 1))] * k,
            lambda k, size: [(2,)] * k,
        ):
            with self.subTest(make_support=make_support), self.assertRaises(ValueError):
                method = Fake()
                method.predict = lambda train, case, k, size: make_support(k, size)
                compare.compare(self.train, self.evaluation, method)
        for path in ([5], [2] * 65):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "lookup"):
                method = Fake()
                method.lookup = lambda case, k: path
                compare.compare(self.train, self.evaluation, method)

    def test_rejects_invalid_share_or_conditional_path(self):
        method = Fake()
        method.predict_shared = lambda train, case, k, size: [[2], [1]] + [[2]] * (k - 2)
        with self.assertRaisesRegex(ValueError, "shared control"):
            compare.compare(self.train, self.evaluation, method)
        method = Fake()
        method.draft_conditional = lambda train, case, k, size, coupling: [3]
        with self.assertRaisesRegex(ValueError, "must reproduce"):
            compare.compare(self.train, self.evaluation, method)
        method.draft_conditional = lambda train, case, k, size, coupling: [3] if coupling else [2] * k
        with self.assertRaisesRegex(ValueError, "escaped"):
            compare.compare(self.train, self.evaluation, method)

    def test_rejects_duplicate_text_and_tokenized_prompt(self):
        for field, value in (("prompt", "  PROMPT  100\n"), ("input", [100, 2])):
            sample = case(200)
            sample[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "duplicate prompt"):
                compare.compare(self.train, dataset(sample), Fake())
        with self.assertRaisesRegex(ValueError, "duplicate prompt"):
            compare.compare(self.train, dataset(case(200), case(200)), Fake())

    def test_rejects_missing_targets_wrong_model_or_bad_trace(self):
        short = dataset(case(200, output=[2]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            compare.compare(self.train, short, Fake())
        other_model = dict(self.evaluation, sha256="b" * 64)
        with self.assertRaisesRegex(ValueError, "model SHA-256 differ"):
            compare.compare(self.train, other_model, Fake())
        bad_anchor = self.evaluation["cases"][0] | {"anchor": 11}
        with self.assertRaisesRegex(ValueError, "rank 1"):
            compare.compare(self.train, dataset(bad_anchor), Fake())
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            compare.read_json(b'{"top": [], "top": [2]}')

    def test_mutation_and_different_evaluation_targets_leave_proposals_unchanged(self):
        def predict(train, case, k, size):
            train[0]["output"].clear()
            case["input"].clear()
            case["top"].clear()
            return [[2]] * k

        fake = Fake()
        fake.predict = predict
        pristine = deepcopy(self.train)
        original = compare.compare(self.train, self.evaluation, fake)["64"]["per_prompt"][0]["arms"]
        counterfactual = compare.compare(self.train, dataset(case(200, output=[3] * 65)), fake)[
            "64"
        ]["per_prompt"][0]["arms"]
        self.assertEqual(self.train, pristine)
        for arm, first in original.items():
            second = counterfactual[arm]
            self.assertEqual(first["draft_ids"], second["draft_ids"])
            self.assertEqual(first["support_sha256"], second["support_sha256"])
        self.assertNotEqual(
            original["position_specific_64"]["accepted_draft_prefix"],
            counterfactual["position_specific_64"]["accepted_draft_prefix"],
        )

    def test_fixed_copy_stays_bounded_even_when_lookup_fills_palette(self):
        sample = case(200)
        sample["input"] = list(range(1000, 1064))
        method = Fake()
        method.lookup = lambda case, k: case["input"][:k]
        arms = compare.compare(self.train, dataset(sample), method)["64"]["per_prompt"][0]["arms"]
        self.assertEqual(arms["fixed_prefill_copy_64"]["draft_ids"], sample["input"])
        self.assertEqual(arms["fixed_prefill_copy_64"]["support_union_size"], 64)
        self.assertGreater(arms["expanded_prefill_copy_64"]["support_union_size"], 64)

    def test_original_traces_reproduce_known_support_ceiling(self):
        traces = compare.read_json(Path(__file__).with_name("traces.json").read_bytes())
        method = SimpleNamespace(
            predict=lambda train, case, k, size: [case["top"][:size]] * k,
            lookup=lambda case, k: [],
        )
        committed = {arm: [] for arm in ("shared_prefill_64", "expanded_prefill_copy_64")}
        for index, trace in enumerate(traces["cases"]):
            train = dict(traces, cases=traces["cases"][:index] + traces["cases"][index + 1:])
            evaluation = dict(traces, cases=[trace])
            row = compare.compare(train, evaluation, method)["64"]["per_prompt"][0]
            for arm in committed:
                committed[arm].append(row["arms"][arm]["support_oracle_committed"])
        self.assertEqual(committed["shared_prefill_64"], [2, 1, 2, 2, 1, 3, 2, 1])
        self.assertEqual(committed["expanded_prefill_copy_64"], [2, 1, 2, 2, 1, 3, 65, 65])


if __name__ == "__main__":
    unittest.main()
