#!/usr/bin/env python3
"""Unit tests for g1_v6_gate_and_price.py (v6.5.6; real-producer schemas + synthetic checks)."""

from __future__ import annotations

import json
import pathlib
import random
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_gate_and_price as gp
import g1_v6_screen_summary as ss


# In the schema of pkg16/submit_clock.hpp (7cba0d82) Tracker::to_json(), emitted by running
# submit_clock::Tracker on synthetic timestamps (values synthetic; CPU reader runs emit {"vulkan": false})
SUBMIT_CLOCK_HPP_SYNTHETIC_FIXTURE: dict = {
    "vulkan": True,
    "table_ok": True,
    "limit_ns": 500000000,
    "stopped_early": False,
    "stopped_where": None,
    "stopped_reason": None,
    "n_submits": 2,
    "n_closed": 2,
    "n_open": 0,
    "max_open": 1,
    "sum_ns": 46020000,
    "sum_ms": 46.02,
    "union_ns": 46020000,
    "union_ms": 46.02,
    "longest_ns": 34020000,
    "longest_ms": 34.02,
    "longest_at": {
        "submit_id": 1,
        "group": "opening",
        "call": 0,
        "n_tokens": 8,
        "queue": "0x1",
        "n_batches": 1,
        "closed_by": "fence",
    },
    "n_over_limit": 0,
    "n_failed_waits": 0,
    "n_failed_submits": 0,
    "n_unwatched_submits": 0,
    "n_missing_table_entries": 0,
    "n_open_at_call_end": 0,
    "n_open_at_boundary": 0,
    "n_negative_durations": 0,
    "n_calls_without_submit": 0,
    "breaches": [],
    "per_group": [
        {"group": "load", "count": 1, "sum_ns": 12000000, "sum_ms": 12.0, "union_ns": 12000000, "union_ms": 12.0, "longest_ns": 12000000, "longest_ms": 12.0, "max_open": 1},
        {"group": "opening", "count": 1, "sum_ns": 34020000, "sum_ms": 34.02, "union_ns": 34020000, "union_ms": 34.02, "longest_ns": 34020000, "longest_ms": 34.02, "max_open": 1},
    ],
    "first_calls": [
        {"call": 0, "phase": "opening", "n_tokens": 8, "n_submits": 1, "sum_ns": 34020000, "sum_ms": 34.02, "union_ns": 34020000, "union_ms": 34.02, "longest_ns": 34020000, "longest_ms": 34.02, "max_open": 1, "submits": [{"submit_id": 1, "s_ns": 34020000, "queue": "0x1", "n_batches": 1, "closed": True, "closed_by": "fence"}]},
    ],
}

# Timings emitted by CPU test binary 4c94fa96 (inkling_reader.cpp 92e76868) on 16 synthetic
# answer-mode items (B=16, --states-dtype f32, --samples 8, yes-no), with submit_clock populated
# by SUBMIT_CLOCK_HPP_SYNTHETIC_FIXTURE (the CPU run itself emitted {"vulkan": false})
READER_4C94FA96_CPU_TIMINGS_WITH_SYNTHETIC_SUBMIT_CLOCK: dict = {
    "model_load_ms": 2.596417,
    "context_ms": 1.12,
    "clear_ms": 0.05,
    "clear_count": 1,
    "clear_longest_ms": 0.05,
    "opening_ms": 2.260542,
    "questions_ms": 5.923417,
    "writing_ms": 25.914333,
    "yes_no_ms": 3.190667,
    "samples_ms": 132.922,
    "storing_states_ms": 0.432499,
    "total_ms": 195.029791,
    "n_calls": 28,
    "stopped_early": False,
    "counts": {
        "clear_calls": 1,
        "opening_tokens": 8,
        "opening_calls": 1,
        "question_suffix_tokens": 64,
        "written_tokens": 192,
        "yes_no_tokens": 32,
        "sample_count": 128,
        "sample_tokens": 1536,
        "stored_state_rows": 208,
    },
    "options": {
        "mode": "answer",
        "group": 16,
        "batch_size": 16,
        "ctx": 2048,
        "piece": 256,
        "ubatch": 256,
        "states_dtype": "f32",
        "reader_sha256": "4c94fa96a08ca8586d9508828b0a33c9a8616bd4fb55896423360bd209a827e3",
        "environment": {
            "GGML_VK_DISABLE_F16": None,
            "GGML_VK_DISABLE_COOPMAT": None,
            "GGML_VK_DISABLE_COOPMAT2": None,
            "LLAMA_FA_KEEP_F32_KV": None,
        },
    },
    "submit_clock": SUBMIT_CLOCK_HPP_SYNTHETIC_FIXTURE,
}


def make_real_groups_check_dict(answers_sha256: str, answers_differ: list[str], n_cut_questions: int, result: str = "pass") -> dict:
    """Exact output schema produced by pkg16/groups.py check (9efd8e6e)."""
    zero_sha = "0" * 64
    return {
        "result": result,
        "reasons": [] if result == "pass" else ["synthetic failure"],
        "groups": zero_sha,
        "group": 16,
        "S": {
            "answers.jsonl": answers_sha256,
            "states.bin": zero_sha,
            "states.bin.meta.json": zero_sha,
        },
        "R": {
            "answers.jsonl": zero_sha,
            "states.bin": zero_sha,
            "states.bin.meta.json": zero_sha,
        },
        "D": {
            "answers.jsonl": answers_sha256,
            "states.bin": zero_sha,
            "states.bin.meta.json": zero_sha,
        },
        "practice": {
            "reading": 1,
            "again": zero_sha,
            "parity": zero_sha,
            "reference": zero_sha,
        },
        "parity": {
            "cut": zero_sha,
            "sample": 18,
            "questions": n_cut_questions,
        },
        "neighbours_kept": {"mean": 0.62, "largest": 3},
        "answers_differ": list(answers_differ),
        "near_ties": {
            aid: {"step": 2, "S": 22, "R": 98, "winner": 22, "runner_up": 98, "raw_margin": 0.005, "ok": True}
            for aid in answers_differ
        },
        "samples": 3200,
        "samples_differ": 0,
        "rival_side": {
            "logp": {"median": 0.0, "p99": 0.0, "largest": 0.0},
            "margin": {"median": 0.0, "p99": 0.0, "largest": 0.0},
            "entropy": {"median": 0.0, "p99": 0.0, "largest": 0.0},
            "log_odds": 0.0,
            "yes_logp": 0.0,
            "no_logp": 0.0,
        },
        "states_side": {"median": 0.0, "p99": 0.0, "largest": 0.0},
    }


class TestG1V6GateAndPrice(unittest.TestCase):
    def _make_answers(self, n: int, tok_len: int = 4) -> list[dict]:
        return [{"id": f"q{i:03d}", "answer_ids": list(range(10, 10 + tok_len))} for i in range(n)]

    def _clean_timings(
        self,
        answer_rows: list[dict],
        full_ms_per_q: float,
        sched_debug: str = "",
        longest_ms: float | None = 50.0,
        include_submit_ms: bool = True,
        stopped_early: bool = False,
        samples_per_q: int = 8,
    ) -> dict:
        n = len(answer_rows)
        written = sum(len(r["answer_ids"]) for r in answer_rows)
        once = 12000.0
        total = once + full_ms_per_q * n
        sc: dict = {"longest_ms": longest_ms} if include_submit_ms else {}
        return {
            "model_load_ms": 10000.0,
            "opening_ms": 2000.0,
            "yes_no_ms": 100.0 * n,
            "samples_ms": 100.0 * n,
            "total_ms": total,
            "stopped_early": stopped_early,
            "counts": {
                "opening_calls": 1,
                "written_tokens": written,
                "stored_state_rows": n + written,
                "sample_count": samples_per_q * n,
                "yes_no_tokens": n,
            },
            "options": {"environment": {"GGML_SCHED_DEBUG": sched_debug} if sched_debug else {}},
            "submit_clock": sc,
        }

    def test_price_tiers_submit_required_and_token_binding(self) -> None:
        rows = self._make_answers(16)
        self.assertEqual(gp.late_reread_count(1250), 50)
        self.assertEqual(gp.stage2_total_chip_questions(1250), 2600)
        self.assertEqual(gp.late_reread_count(1400), 56)
        self.assertEqual(gp.stage2_total_chip_questions(1400), 2912)

        p1 = gp.evaluate_price(self._clean_timings(rows, 1200.0), rows)
        self.assertEqual(p1["verdict"], "pass_n_half_1400")
        self.assertEqual(p1["selected_stage2_n_half"], 1400)

        p2 = gp.evaluate_price(self._clean_timings(rows, 1300.0), rows)
        self.assertEqual(p2["verdict"], "pass_n_half_1250")
        self.assertEqual(p2["selected_stage2_n_half"], 1250)

        p3 = gp.evaluate_price(self._clean_timings(rows, 1400.0), rows)
        self.assertFalse(p3["fits_full_rivals_n1250"])

        self.assertFalse(gp.evaluate_price(self._clean_timings(rows, 1200.0, longest_ms=501.0), rows)["submit_ok"])
        self.assertTrue(gp.evaluate_price(self._clean_timings(rows, 1200.0, longest_ms=499.0), rows)["submit_ok"])

        # Missing longest_ms, None, old fake key, and CPU-only submit_clock MUST fail closed
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, include_submit_ms=False), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, longest_ms=None), rows)
        with self.assertRaises(ValueError):
            t_old = self._clean_timings(rows, 1200.0)
            t_old["submit_clock"] = {"longest_submit_ms": 50.0}
            gp.evaluate_price(t_old, rows)
        with self.assertRaises(ValueError):
            t_cpu = self._clean_timings(rows, 1200.0)
            t_cpu["submit_clock"] = {"vulkan": False}
            gp.evaluate_price(t_cpu, rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, stopped_early=True), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, samples_per_q=0), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0), rows[:15])
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, sched_debug="2"), rows)

    def test_cpu_4c94fa96_timings_shape_and_stage0_gate(self) -> None:
        # Feed CPU test binary 4c94fa96 timings (with synthetic submit_clock.hpp fixture) + check_answer_vs_ref.py shape into Stage 0
        rows = self._make_answers(16, tok_len=12)
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            txt = "\n".join(json.dumps(r) for r in rows) + "\n"
            for nm in ("g1.jsonl", "ref.jsonl", "cand.jsonl", "timing_ans.jsonl"):
                (d / nm).write_text(txt, encoding="utf-8")
            (d / "timings.json").write_text(json.dumps(READER_4C94FA96_CPU_TIMINGS_WITH_SYNTHETIC_SUBMIT_CLOCK), encoding="utf-8")

            good_rep = {
                "mode": "answer_vs_ref",
                "judged_source": "both_logits_dumps",
                "status": "pass",
                "pass": True,
                "limits": gp.FROZEN_LOGIT_LIMITS,
                "states": {"checked": True, "pass": True, "dtype": "float32", "limits": gp.FROZEN_STATES_LIMITS},
                "cand_sha256": gp.sha256_file(d / "cand.jsonl"),
                "ref_sha256": gp.sha256_file(d / "ref.jsonl"),
            }
            (d / "rep_ok.json").write_text(json.dumps(good_rep), encoding="utf-8")
            out_ok = gp.check_stage0_gate(
                d / "rep_ok.json", d / "cand.jsonl", d / "ref.jsonl", d / "g1.jsonl",
                d / "timings.json", d / "timing_ans.jsonl",
            )
            self.assertEqual(out_ok["record_type"], "g1_v6_5_stage0_gate")
            self.assertTrue(out_ok["pass"], out_ok)
            self.assertEqual(out_ok["price"]["longest_submit_ms"], 34.02)
            self.assertEqual(out_ok["price"]["selected_stage2_n_half"], 1400)

            # Also verify tier 1,250 and float16 rejection
            (d / "timings_1250.json").write_text(json.dumps(self._clean_timings(rows, 1300.0)), encoding="utf-8")
            out_1250 = gp.check_stage0_gate(
                d / "rep_ok.json", d / "cand.jsonl", d / "ref.jsonl", d / "g1.jsonl",
                d / "timings_1250.json", d / "timing_ans.jsonl",
            )
            self.assertTrue(out_1250["pass"])
            self.assertEqual(out_1250["price"]["selected_stage2_n_half"], 1250)

            bad_f16 = json.loads(json.dumps(good_rep))
            bad_f16["states"]["dtype"] = "float16"
            (d / "rep_f16.json").write_text(json.dumps(bad_f16), encoding="utf-8")
            self.assertFalse(gp.check_stage0_gate(
                d / "rep_f16.json", d / "cand.jsonl", d / "ref.jsonl", d / "g1.jsonl",
                d / "timings.json", d / "timing_ans.jsonl",
            )["pass"])

    def test_stage1_fail_closed_rebuild_and_futility_bars_with_real_groups_schema(self) -> None:
        rng = random.Random(42)
        rows = self._make_answers(400)
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            items = []
            for i, r in enumerate(rows):
                y = (i % 3 == 0)
                s_ot = (0.4 if y else -0.4) + rng.gauss(0, 1.0)
                s_h = (0.9 if y else -0.9) + rng.gauss(0, 0.8)
                items.append({
                    "id": r["id"],
                    "group": r["id"],
                    "valid": (i >= 4),
                    "wrong": y,
                    "cv5_oof_scores": {"O+T+H": s_h, "O+T": s_ot},
                })
            p_items = d / "items.jsonl"
            p_ans = d / "answers.jsonl"
            p_st = d / "states.bin"
            p_tm = d / "timings.json"
            p_gc = d / "groups_check.json"
            p_sum = d / "summary.json"

            p_items.write_text("\n".join(json.dumps(x) for x in items) + "\n", encoding="utf-8")
            p_ans.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            p_st.write_bytes(b"\x01" * 64)
            p_tm.write_text(json.dumps(self._clean_timings(rows, 1300.0)), encoding="utf-8")
            good_gc = make_real_groups_check_dict(gp.sha256_file(p_ans), ["q364"], 19, result="pass")
            p_gc.write_text(json.dumps(good_gc), encoding="utf-8")

            summary = ss.build_screen_summary(p_items, p_ans, p_st, p_tm, p_gc)
            p_sum.write_text(json.dumps(summary), encoding="utf-8")

            r_ok = gp.check_stage1_futility_gate(p_sum, p_items, p_ans, p_st, p_tm, p_gc)
            self.assertEqual(r_ok["record_type"], "g1_v6_5_stage1_futility_gate")
            self.assertTrue(r_ok["pass"], r_ok)
            self.assertTrue(r_ok["summary_rebuilt_and_verified"])
            self.assertEqual(r_ok["result"], "proceed_to_stage2")

            # Tamper with screen_states.bin -> binding check MUST catch it
            p_st.write_bytes(b"\x02" * 64)
            r_tamp_st = gp.check_stage1_futility_gate(p_sum, p_items, p_ans, p_st, p_tm, p_gc)
            self.assertFalse(r_tamp_st["pass"])
            self.assertTrue(any("binding_mismatch_screen_states_sha256" in s for s in r_tamp_st["stop_reasons"]))
            p_st.write_bytes(b"\x01" * 64)

            # Tamper with screen_items.jsonl -> binding check MUST catch it
            p_items_bad = d / "items_tampered.jsonl"
            p_items_bad.write_text(p_items.read_text(encoding="utf-8") + " ", encoding="utf-8")
            r_tamp_it = gp.check_stage1_futility_gate(p_sum, p_items_bad, p_ans, p_st, p_tm, p_gc)
            self.assertFalse(r_tamp_it["pass"])
            self.assertTrue(any("binding_mismatch_screen_items_sha256" in s for s in r_tamp_it["stop_reasons"]))

            # Hand-edited summary.json (even with valid hashes) -> independent rebuild catches it
            forged = json.loads(json.dumps(summary))
            forged["cv5_n320_grid_lead_vs_ot"] = 0.999
            p_forged = d / "summary_forged.json"
            p_forged.write_text(json.dumps(forged), encoding="utf-8")
            r_forged = gp.check_stage1_futility_gate(p_forged, p_items, p_ans, p_st, p_tm, p_gc)
            self.assertFalse(r_forged["pass"])
            self.assertFalse(r_forged["summary_rebuilt_and_verified"])
            self.assertTrue(any("summary_rebuild_mismatch" in s for s in r_forged["stop_reasons"]))

            # Missing empirical_p_invalid in summary -> caught explicitly (no 0.0 default)
            no_inv = json.loads(json.dumps(summary))
            del no_inv["empirical_p_invalid"]
            p_no_inv = d / "summary_no_inv.json"
            p_no_inv.write_text(json.dumps(no_inv), encoding="utf-8")
            r_no_inv = gp.check_stage1_futility_gate(p_no_inv, p_items, p_ans, p_st, p_tm, p_gc)
            self.assertFalse(r_no_inv["pass"])
            self.assertTrue(any("missing_required_field" in s for s in r_no_inv["stop_reasons"]))

            # Real high p_wrong > 0.60 and futility <= 0 -> legitimately rebuilt and stopped by Bar 2 + Bar 3
            bad_items = []
            for i, r in enumerate(rows):
                y = (i % 10 < 7)  # 70% wrong > 60%
                s = (0.4 if y else -0.4) + rng.gauss(0, 1.0)
                bad_items.append({
                    "id": r["id"],
                    "group": r["id"],
                    "valid": True,
                    "wrong": y,
                    "cv5_oof_scores": {"O+T+H": s, "O+T": s},
                })
            p_bad_it = d / "bad_items.jsonl"
            p_bad_it.write_text("\n".join(json.dumps(x) for x in bad_items) + "\n", encoding="utf-8")
            bad_sum = ss.build_screen_summary(p_bad_it, p_ans, p_st, p_tm, p_gc)
            p_bad_sum = d / "bad_summary.json"
            p_bad_sum.write_text(json.dumps(bad_sum), encoding="utf-8")
            r_bad = gp.check_stage1_futility_gate(p_bad_sum, p_bad_it, p_ans, p_st, p_tm, p_gc)
            self.assertFalse(r_bad["pass"])
            self.assertTrue(r_bad["summary_rebuilt_and_verified"])
            self.assertTrue(any("bar2_p_wrong_too_high" in s for s in r_bad["stop_reasons"]))
            self.assertTrue(any("bar3_cv_futility" in s for s in r_bad["stop_reasons"]))


if __name__ == "__main__":
    unittest.main()
