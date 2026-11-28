"""Regression checks for the fresh development gate using fabricated receipts."""

import hashlib
import unittest

from fresh_capped_score import ARMS, DESIGN_KEYS, COPY, SI, SO, ORD, InvalidComparison, inspect_receipt, replay_pass


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class FreshScoreTests(unittest.TestCase):
    def setUp(self):
        self.freeze = {"family_budget_seconds": 2, "setup_steps": 45, "norm_cap_multiplier": 1,
                       "max_new_tokens": 320, "families": {}}
        self.freeze.update(model_id="fake", model_sha256={"stub": sha("toy")}, reserved_token_id=4,
                           verifier_timeout_seconds=2, seed=10, teacher_demo_tokens=72)
        self.call_specs = {}
        self.problems = []
        self.replays = []
        self.receipt = {"freeze_sha256": "frozen", "resident_model_setup_ns": 18, "families": [], "gpu_lease": {
            "lease_held_for_full_run": True, "exclusive_maintained_throughout_run": True,
            "watchdog_polls": 2, "mid_run_intrusions": []}}
        self.receipt.update(model_id="fake", model_sha256=self.freeze["model_sha256"],
                            design={k: self.freeze[k] for k in DESIGN_KEYS})
        for family in ("a", "b", "c"):
            ids = [family + str(i) for i in range(3)]
            self.freeze["families"][family] = ids
            self.problems.extend({"problem_id": pid, "family": family, "helper_name": family,
                                  "public_cases": [{}], "hidden_cases": [{}]} for pid in ids)
            self.call_specs.update({pid: {"forced_call_args": "(x)"} for pid in ids})
            arms = {}
            for arm in ARMS:
                row_hash = sha("independent" if arm == SO else "copied")
                exposure = sha("summary" if arm == ORD else "compact")
                norm = 0.4 if arm == SI else 0
                setup = {"summary_text": "summary", "cap_l2": 0.8, "base_input_l2": 0.8,
                         "signature_token_ids": [5, 6], "signature_token_norms_l2": [0.8, 0.8],
                         "forward_passes": 45, "backward_passes": 45, "tokens_processed": 550,
                         "loss_position_counts": {"post_call": 10}, "projection_steps": 45, "projection_max_post_l2": 0.8, "actual_steps": 45,
                         "input_delta_l2": norm, "corpus_sha256": sha("corpus"), "output_row_sha256": row_hash}
                cells = [
                    {"problem_id": pid, "family": family, "total_cases": 2, "passed_cases": 0,
                     "runtime_helper_calls": 0, "continuation_passed": False, "verifier_status": "fail",
                     "generated_continuation": "    return 1", "generated_tokens": 2,
                     "verifier": {"passed": False, "status": "fail", "passed_cases": 0,
                                  "runtime_helper_calls": 0, "total_cases": 2}, "generated_token_ids": [3, 4], "completed_at_ns": 150 + i,
                     "prefix_ids_sha256": sha("prefix"), "forced_token_ids": [3 if arm == ORD else 4, 2],
                     "forced_call_args": "(x)", "pre_call_ids_sha256": sha("ids"), "pre_call_logits_sha256": row_hash,
                     "output_row_sha256": row_hash, "input_delta_l2": norm,
                     "exposure_sha256": exposure, "exposure_tokens": 10} for i, pid in enumerate(ids)
                ]
                arms[arm] = {"budget_ns": 2_000_000_000, "elapsed_ns": 200,
                             "phase_ns": {"resident_model_setup": 18, "teacher_corpus": 22, "fit": 60, "generation": 88, "verification": 12},
                             "cells": cells, "setup": setup}
            self.receipt["families"].append({"family": family, "helper_name": family, "arms": arms})

    def case(self, family, arm, idx):
        return self.receipt["families"][family]["arms"][arm]["cells"][idx]

    def win(self, family, arm, idx):
        self.case(family, arm, idx).update(continuation_passed=True, verifier_status="pass",
                                          passed_cases=2, runtime_helper_calls=1)

        self.case(family, arm, idx)["verifier"].update(status="pass", passed=True, passed_cases=2, runtime_helper_calls=1)

    def score(self):
        return inspect_receipt(self.receipt, self.freeze, "frozen", self.problems, self.call_specs, lambda _: "summary",
                               lambda p, a, c, f: self.replays.append((p["problem_id"], a)))

    def test_gate_counts_independent_control_and_family_regressions(self):
        self.win(0, SI, 0)
        self.win(2, COPY, 1)
        self.win(2, ORD, 2)
        result = self.score()
        self.assertEqual(result["verdict"], "PROCEED_TO_DEV_PREDICTOR")
        self.assertFalse(result["eligible_for_rung3"])
        self.assertCountEqual(self.replays, [("a0", SI), ("c1", COPY), ("c2", ORD)])
        self.assertEqual(result["overall"]["paired_against"][COPY]["net"], 0)
        self.assertEqual(result["overall"]["paired_against"][SO]["net"], 1)
        self.assertEqual(result["by_family"]["c"]["paired_against"][ORD]["problem_ids"]["control_only"], ["c2"])

    def test_zero_mixed_and_timeouts(self):
        self.win(1, SI, 0)
        self.win(1, COPY, 0)
        self.case(2, SO, 0).update(verifier_status="timeout")
        self.case(2, SO, 0)["verifier"]["status"] = "timeout"
        self.case(2, SO, 2).update(verifier_status="budget_timeout", completed_at_ns=None)
        result = self.score()
        self.assertEqual(result["verdict"], "PARK_ZERO_CAUSAL_WINS")
        self.assertEqual(result["overall"]["verifier_status_counts"][SO],
                         {"timeout": 1, "budget_timeout": 1, "fail": 7})
        self.assertEqual(result["overall"]["n"], 9)
        self.win(1, SI, 1)
        self.win(1, ORD, 1)
        self.assertEqual(self.score()["verdict"], "REVIEW_MIXED")

    def test_missing_or_unequal_pre_call_witness_invalidates_gate(self):
        for wrong in (sha("other"), None):
            self.case(2, COPY, 2)["pre_call_logits_sha256"] = wrong
            result = self.score()
            self.assertEqual(result["verdict"], "INVALID_COMPARISON")
            self.assertEqual(result["overall"]["n"], 9)

    def test_rejects_late_or_partial_pass_and_unequal_budget(self):
        self.win(1, SI, 1)
        cell = self.case(1, SI, 1)
        for field, invalid in (("completed_at_ns", 2_000_000_001), ("passed_cases", 1), ("runtime_helper_calls", 0)):
            original = cell[field]
            cell[field] = invalid
            with self.subTest(field=field), self.assertRaises(InvalidComparison):
                self.score()
            cell[field] = original
        self.receipt["families"][1]["arms"][SO]["budget_ns"] += 1
        with self.assertRaises(InvalidComparison):
            self.score()

    def test_duplicate_case_and_projection_overrun_fail_closed(self):
        self.receipt["families"][0]["arms"][SI]["setup"]["projection_max_post_l2"] = 1.1
        with self.assertRaisesRegex(InvalidComparison, "projection"):
            self.score()
        self.receipt["families"][0]["arms"][SI]["setup"]["projection_max_post_l2"] = 0.8
        self.case(0, COPY, 2)["problem_id"] = "a1"
        with self.assertRaisesRegex(InvalidComparison, "duplicated"):
            self.score()


    def test_replay_saved_development_continuations_and_detect_changed_source(self):
        from fresh_capped_families import FRESH_FORCED_CALL_SPECS, FRESH_PROBLEMS, fresh_helper_bindings
        from helpers import HELPER_SPECS
        from verifier import SingleBindRegistry, verify_candidate

        problem = FRESH_PROBLEMS[0]
        spec = FRESH_FORCED_CALL_SPECS[problem["problem_id"]]
        helper = problem["helper_name"]
        cases = problem["public_cases"] + problem["hidden_cases"]
        original_specs = dict(HELPER_SPECS)
        with fresh_helper_bindings():
            for arm, operator in ((SI, "<H0>"), (ORD, helper)):
                tail = spec["reference_post_call"].replace("{OP}", operator)
                source = spec["pre_call_code"] + operator + spec["forced_call_args"] + tail
                binding = None if arm == ORD else SingleBindRegistry().bind_once(helper, 4)
                actual = verify_candidate(source, problem["entry_point"], cases, helper_name=helper,
                                          binding=binding, arm_uses_alias=arm != ORD)
                self.assertTrue(actual["passed"])
                cell = {**actual, "generated_continuation": tail, "candidate_source": source}
                replay_pass(problem, arm, cell, self.freeze)
                cell["candidate_source"] = ""
                with self.assertRaisesRegex(InvalidComparison, "differs from generated source"):
                    replay_pass(problem, arm, cell, self.freeze)
        self.assertEqual(HELPER_SPECS, original_specs)

    def test_unmatched_operands_and_shared_fit_charge(self):
        self.case(1, ORD, 0)["forced_call_args"] = "(y)"
        with self.assertRaisesRegex(InvalidComparison, "operands"):
            self.score()
        self.case(1, ORD, 0)["forced_call_args"] = "(x)"
        phases = self.receipt["families"][1]["arms"][COPY]["phase_ns"]
        phases["fit"] -= 1
        phases["generation"] += 1
        with self.assertRaisesRegex(InvalidComparison, "different fit time"):
            self.score()


if __name__ == "__main__":
    unittest.main()
