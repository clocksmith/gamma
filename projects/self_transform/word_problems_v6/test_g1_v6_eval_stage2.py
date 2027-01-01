#!/usr/bin/env python3
"""Unit tests for g1_v6_eval_stage2.py (v6.5; synthetic data only; zero private files)."""

from __future__ import annotations

from decimal import InvalidOperation
import json
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_eval_stage2 as ev


class TestG1V6EvalStage2(unittest.TestCase):
    def test_exact_vs_block_eval_with_ties_and_invalids(self) -> None:
        items = [
            {"valid": False, "wrong": False, "O+T+H": 0.0},
            {"valid": True, "wrong": True, "O+T+H": 1.0},
            {"valid": True, "wrong": False, "O+T+H": 1.0},
            {"valid": True, "wrong": True, "O+T+H": 0.5},
            {"valid": True, "wrong": False, "O+T+H": 0.2},
            {"valid": True, "wrong": False, "O+T+H": 0.1},
        ]
        blocks = ev._prebuild_arm_blocks(items, "O+T+H")
        for weights in ([1, 1, 1, 1, 1, 1], [2, 0, 1, 2, 0, 1], [0, 3, 1, 0, 2, 0]):
            tot = sum(weights)
            m1 = ev.eval_arm_exact(items, "O+T+H", weights, tot)
            m2 = ev._eval_blocks(blocks, weights, tot)
            for a, b in zip(m1, m2):
                self.assertAlmostEqual(a, b, places=12)

    def test_four_distinct_verdicts_and_open_power_context(self) -> None:
        rng = random.Random(12345)
        n = 400
        strong = []
        for i in range(n):
            y = (i % 2 == 0)
            s_base = (0.3 if y else -0.3) + rng.gauss(0, 1.0)
            s_h = (1.5 if y else -1.5) + rng.gauss(0, 0.5)
            strong.append({
                "group": f"g{i // 2}" if i < 20 else f"s{i}",
                "valid": (i >= 8),
                "wrong": y,
                "scores": {
                    "O+T+H": s_h,
                    "O+T": s_base,
                    "O": s_base - 0.1,
                    "O+T, no extras": s_base - 0.05,
                    "raw_log_probability": s_base + 0.1,
                },
            })
        r_pass = ev._evaluate_stage2_core(strong, n_boot=300, seed=ev.PRODUCTION_SEED, margin=ev.PRODUCTION_MARGIN)
        self.assertEqual(r_pass["record_type"], "g1_v6_5_stage2_aggregate_result")
        self.assertEqual(r_pass["primary_estimand"]["verdict"], "pass")
        self.assertEqual(r_pass["primary_estimand"]["frozen_verdict_wording"], ev.FROZEN_VERDICT_WORDINGS["pass"])

        null_items = []
        for i in range(n):
            y = (i % 2 == 0)
            s = (0.5 if y else -0.5) + rng.gauss(0, 1.0)
            null_items.append({
                "group": f"s{i}",
                "valid": True,
                "wrong": y,
                "scores": {"O+T+H": s, "O+T": s, "O": s, "O+T, no extras": s, "raw_log_probability": s},
            })
        r_ub = ev._evaluate_stage2_core(null_items, n_boot=300, seed=ev.PRODUCTION_SEED, margin=ev.PRODUCTION_MARGIN)
        self.assertEqual(r_ub["primary_estimand"]["verdict"], "no_useful_gain_upper_bound")
        self.assertEqual(r_ub["verdict_branch"], "judged_on_n_judge")
        self.assertEqual(r_ub["primary_estimand"]["frozen_verdict_wording"], ev.FROZEN_VERDICT_WORDINGS["no_useful_gain_upper_bound"])

        mild = []
        for i in range(n):
            y = (i % 2 == 0)
            s_base = (0.3 if y else -0.3) + rng.gauss(0, 1.0)
            s_h = s_base + (0.06 if y else -0.06) + rng.gauss(0, 0.35)
            mild.append({
                "group": f"s{i}",
                "valid": True,
                "wrong": y,
                "scores": {"O+T+H": s_h, "O+T": s_base, "O": s_base, "O+T, no extras": s_base, "raw_log_probability": s_base},
            })
        r_open = ev._evaluate_stage2_core(mild, n_boot=300, seed=ev.PRODUCTION_SEED, margin=ev.PRODUCTION_MARGIN)
        self.assertEqual(r_open["primary_estimand"]["verdict"], "open")
        self.assertIn("13.0-15.3%", r_open["primary_estimand"]["frozen_verdict_wording"])
        self.assertIn("9.1-11.2%", r_open["primary_estimand"]["frozen_verdict_wording"])
        self.assertIn("62.3-82.6%", r_open["primary_estimand"]["frozen_verdict_wording"])
        self.assertIn("40.0-43.8%", r_open["primary_estimand"]["frozen_verdict_wording"])
        self.assertEqual(r_open["primary_estimand"]["four_rival_power_context"], ev.FOUR_RIVAL_POWER_CONTEXT_N1250_GOAL004)

        es = ev.make_early_stop_verdict({
            "n_fit": 1250,
            "states_joined": False,
            "weights_sha256": "a" * 64,
            "fit_answers_sha256": "b" * 64,
        })
        self.assertEqual(es["record_type"], "g1_v6_5_stage2_aggregate_result")
        self.assertEqual(es["primary_estimand"]["verdict"], "no_useful_gain_no_state_joined")
        self.assertEqual(es["verdict_branch"], "early_stop_before_judge")
        self.assertFalse(es["n_judge_opened"])

    def test_sealed_binding_fixed_opened_judge_marker_and_decimal_strictness(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            seal_dir = d / "seal"
            seal_dir.mkdir()
            other_dir = d / "other"
            other_dir.mkdir()

            p_sc = d / "stage2_scores.jsonl"
            p_ky = seal_dir / "keys-judge-1250.jsonl"
            p_ky_other = other_dir / "keys-judge-1250.jsonl"
            p_seal = seal_dir / "seal-v6.json"
            p_bind = d / "stage2_binding.json"
            p_srec = d / "sealed_record.json"
            p_open = seal_dir / "opened-judge"

            score_rows = [
                {"id": "q1", "group": "g1", "valid": True, "value": "42", "scores": {"O+T+H": 0.1, "O+T": 0.2, "O": 0.2, "O+T, no extras": 0.2, "raw_log_probability": 0.2}},
                {"id": "q2", "group": "g2", "valid": True, "value": "99", "scores": {"O+T+H": 0.9, "O+T": 0.1, "O": 0.1, "O+T, no extras": 0.1, "raw_log_probability": 0.1}},
                {"id": "q3", "group": "g3", "valid": False, "value": None, "scores": {"O+T+H": 1.0, "O+T": 1.0, "O": 1.0, "O+T, no extras": 1.0, "raw_log_probability": 1.0}},
            ]
            key_rows = [
                {"id": "q1", "key": "42.0"},
                {"id": "q2", "key": "100"},
                {"id": "q3", "key": "5"},
            ]
            p_sc.write_text("\n".join(json.dumps(x) for x in score_rows) + "\n", encoding="utf-8")
            ky_txt = "\n".join(json.dumps(x) for x in key_rows) + "\n"
            p_ky.write_text(ky_txt, encoding="utf-8")
            p_ky_other.write_text(ky_txt, encoding="utf-8")
            sc_sha = ev.sha256_file(p_sc)
            ky_sha = ev.sha256_file(p_ky)

            seal_obj = {"record": "g1_v6_split_seal", "files": {"keys-judge-1250.jsonl": ky_sha}}
            p_seal.write_text(json.dumps(seal_obj), encoding="utf-8")
            seal_sha = ev.sha256_file(p_seal)

            bind_obj = {
                "selected_stage2_n_half": 1250,
                "seal_json_sha256": seal_sha,
                "scores_sha256": sc_sha,
                "weights_sha256": "1" * 64,
                "judge_answers_sha256": "2" * 64,
                "judge_states_sha256": "3" * 64,
                "states_joined": True,
            }
            srec_obj = {
                "selected_stage2_n_half": 1250,
                "seal_json_sha256": seal_sha,
                "keys_judge_sha256": ky_sha,
                "weights_sha256": "1" * 64,
                "judge_answers_sha256": "2" * 64,
                "judge_states_sha256": "3" * 64,
                "states_joined": True,
            }
            p_bind.write_text(json.dumps(bind_obj), encoding="utf-8")
            p_srec.write_text(json.dumps(srec_obj), encoding="utf-8")

            # keys-judge in a different directory than seal-v6.json MUST fail BEFORE burning marker
            with self.assertRaises(ValueError):
                ev.evaluate_stage2_locked(
                    scores_jsonl=p_sc, keys_judge_jsonl=p_ky_other, binding_json=p_bind,
                    sealed_record_json=p_srec, seal_json=p_seal,
                    enforce_n_half_row_count=False,
                )
            self.assertFalse(p_open.exists(), "Wrong keys dir must NOT burn opened-judge")

            # Tampered hash check MUST fail BEFORE creating opened-judge!
            p_srec_bad = d / "sealed_record_bad.json"
            p_srec_bad.write_text(json.dumps({**srec_obj, "weights_sha256": "9" * 64}), encoding="utf-8")
            with self.assertRaises(ValueError):
                ev.evaluate_stage2_locked(
                    scores_jsonl=p_sc, keys_judge_jsonl=p_ky, binding_json=p_bind,
                    sealed_record_json=p_srec_bad, seal_json=p_seal,
                    enforce_n_half_row_count=False,
                )
            self.assertFalse(p_open.exists(), "Failed hash check must NOT burn opened-judge")

            # Tamper checks on every other field
            for bad_field in ("keys_judge_sha256", "judge_answers_sha256", "judge_states_sha256", "seal_json_sha256"):
                with self.assertRaises(ValueError):
                    ev.verify_stage2_scores_and_keys_binding(p_sc, p_ky, bind_obj, {**srec_obj, bad_field: "9" * 64}, p_seal)
            with self.assertRaises(ValueError):
                ev.verify_stage2_scores_and_keys_binding(p_sc, p_ky, {**bind_obj, "scores_sha256": "9" * 64}, srec_obj, p_seal)
            with self.assertRaises(ValueError):
                ev.verify_stage2_scores_and_keys_binding(p_sc, p_ky, {**bind_obj, "states_joined": False}, {**srec_obj, "states_joined": False}, p_seal)

            # Valid opening succeeds, creates seal_dir/opened-judge, and blocks any second opening!
            res = ev.evaluate_stage2_locked(
                scores_jsonl=p_sc, keys_judge_jsonl=p_ky, binding_json=p_bind,
                sealed_record_json=p_srec, seal_json=p_seal,
                enforce_n_half_row_count=False,
            )
            self.assertTrue(p_open.exists())
            self.assertEqual(p_open.read_text(encoding="ascii"), "marks opened once\n")
            self.assertEqual(res["n_wrong"], 2)  # q2 wrong + q3 invalid

            with self.assertRaises(FileExistsError):
                ev.evaluate_stage2_locked(
                    scores_jsonl=p_sc, keys_judge_jsonl=p_ky, binding_json=p_bind,
                    sealed_record_json=p_srec, seal_json=p_seal,
                    enforce_n_half_row_count=False,
                )

            # Exact Decimal(r["key"]) matching run.py rejects commas in keys
            with self.assertRaises(InvalidOperation):
                ev.join_scores_with_keys_in_memory(
                    score_rows[:1], [{"id": "q1", "key": "1,000"}]
                )

    def test_cli_refuses_overrides_items_mode_and_opened_marker_flag(self) -> None:
        script = str(pathlib.Path(__file__).parent / "g1_v6_eval_stage2.py")
        for flag in ("--margin", "--boot", "--seed", "--items-jsonl", "--opened-marker"):
            proc = subprocess.run(
                [
                    sys.executable, "-B", script, "judge",
                    "--scores-jsonl", "/dev/null",
                    "--keys-judge-jsonl", "/dev/null",
                    "--binding-json", "/dev/null",
                    "--sealed-record-json", "/dev/null",
                    "--seal-json", "/dev/null",
                    flag, "1",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0, f"CLI must reject {flag}")


if __name__ == "__main__":
    unittest.main()
