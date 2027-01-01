#!/usr/bin/env python3
"""Unit tests for g1_v6_gate_and_price.py (v6.5; synthetic fixtures only)."""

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


class TestG1V6GateAndPrice(unittest.TestCase):
    def _make_answers(self, n: int, tok_len: int = 4) -> list[dict]:
        return [{"id": f"q{i:03d}", "answer_ids": list(range(10, 10 + tok_len))} for i in range(n)]

    def _clean_timings(
        self,
        answer_rows: list[dict],
        full_ms_per_q: float,
        sched_debug: str = "",
        longest_submit_ms: float | None = 50.0,
        include_submit_key: bool = True,
        stopped_early: bool = False,
        samples_per_q: int = 8,
    ) -> dict:
        # Synthetic round example timings only (not measured values)
        n = len(answer_rows)
        written = sum(len(r["answer_ids"]) for r in answer_rows)
        once = 12000.0
        total = once + full_ms_per_q * n
        sc = {"longest_submit_ms": longest_submit_ms} if include_submit_key else {}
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

        self.assertFalse(gp.evaluate_price(self._clean_timings(rows, 1200.0, longest_submit_ms=501.0), rows)["submit_ok"])
        self.assertTrue(gp.evaluate_price(self._clean_timings(rows, 1200.0, longest_submit_ms=499.0), rows)["submit_ok"])

        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, include_submit_key=False), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, longest_submit_ms=None), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, stopped_early=True), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, samples_per_q=0), rows)
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0), rows[:15])
        with self.assertRaises(ValueError):
            gp.evaluate_price(self._clean_timings(rows, 1200.0, sched_debug="2"), rows)

    def test_stage0_gate_end_to_end(self) -> None:
        rows = self._make_answers(16)
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            txt = "\n".join(json.dumps(r) for r in rows) + "\n"
            for nm in ("g1.jsonl", "ref.jsonl", "cand.jsonl", "timing_ans.jsonl"):
                (d / nm).write_text(txt, encoding="utf-8")
            (d / "timings.json").write_text(json.dumps(self._clean_timings(rows, 1300.0)), encoding="utf-8")

            good_rep = {
                "status": "pass",
                "pass": True,
                "limits": gp.FROZEN_LOGIT_LIMITS,
                "states": {"pass": True, "dtype": "float32", "limits": gp.FROZEN_STATES_LIMITS},
                "cand_sha256": gp.sha256_file(d / "cand.jsonl"),
                "ref_sha256": gp.sha256_file(d / "ref.jsonl"),
            }
            (d / "rep_ok.json").write_text(json.dumps(good_rep), encoding="utf-8")
            out_ok = gp.check_stage0_gate(
                d / "rep_ok.json", d / "cand.jsonl", d / "ref.jsonl", d / "g1.jsonl",
                d / "timings.json", d / "timing_ans.jsonl",
            )
            self.assertEqual(out_ok["record_type"], "g1_v6_5_stage0_gate")
            self.assertTrue(out_ok["pass"])
            self.assertEqual(out_ok["price"]["selected_stage2_n_half"], 1250)

            bad_f16 = json.loads(json.dumps(good_rep))
            bad_f16["states"]["dtype"] = "float16"
            (d / "rep_f16.json").write_text(json.dumps(bad_f16), encoding="utf-8")
            self.assertFalse(gp.check_stage0_gate(
                d / "rep_f16.json", d / "cand.jsonl", d / "ref.jsonl", d / "g1.jsonl",
                d / "timings.json", d / "timing_ans.jsonl",
            )["pass"])

    def test_stage1_fail_closed_rebuild_and_futility_bars(self) -> None:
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
            good_gc = {
                "result": "pass",
                "answers_sha256": gp.sha256_file(p_ans),
                "n_moved": 1,
                "n_cut_questions": 19,
            }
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
