#!/usr/bin/env python3
"""Unit tests for g1_v6_screen_summary.py (v6.5; synthetic fixtures only)."""

from __future__ import annotations

import json
import pathlib
import random
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_screen_summary as ss


class TestG1V6ScreenSummary(unittest.TestCase):
    def test_summary_computation_hash_binding_and_fail_closed_checks(self) -> None:
        rng = random.Random(99)
        n = 400
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            items_rows = []
            ans_rows = []
            for i in range(n):
                rid = f"s-{i:03d}"
                y = (i % 3 == 0)
                v = (i >= 4)
                s_ot = (0.4 if y else -0.4) + rng.gauss(0, 1.0)
                s_h = (0.9 if y else -0.9) + rng.gauss(0, 0.8)
                items_rows.append({
                    "id": rid,
                    "group": f"g{i // 2}" if i < 16 else rid,
                    "valid": v,
                    "wrong": y,
                    "cv5_oof_scores": {"O+T+H": s_h, "O+T": s_ot},
                })
                ans_rows.append({"id": rid, "answer_ids": [10, 20, 30]})

            p_items = d / "items.jsonl"
            p_ans = d / "answers.jsonl"
            p_st = d / "states.bin"
            p_tm = d / "timings.json"
            p_gc = d / "groups_check.json"

            p_items.write_text("\n".join(json.dumps(r) for r in items_rows) + "\n", encoding="utf-8")
            p_ans.write_text("\n".join(json.dumps(r) for r in ans_rows) + "\n", encoding="utf-8")
            p_st.write_bytes(b"\x00" * 64)
            p_tm.write_text(json.dumps({"total_ms": 500000.0}) + "\n", encoding="utf-8")
            good_gc = {
                "result": "pass",
                "answers_sha256": ss.sha256_file(p_ans),
                "n_moved": 1,
                "n_cut_questions": 19,
            }
            p_gc.write_text(json.dumps(good_gc) + "\n", encoding="utf-8")

            out = ss.build_screen_summary(p_items, p_ans, p_st, p_tm, p_gc)
            self.assertEqual(out["record_type"], "g1_v6_5_stage1_screen_summary")
            self.assertEqual(out["n_screen"], 400)
            self.assertEqual(out["n_invalid"], 4)
            self.assertTrue(out["groups_check_passed"])
            self.assertGreater(out["cv5_n320_grid_lead_vs_ot"], 0.05)
            self.assertGreater(out["cv5_n320_dauc_vs_ot"], 0.05)
            self.assertEqual(out["bound_hashes"]["screen_answers_sha256"], ss.sha256_file(p_ans))
            self.assertEqual(out["bound_hashes"]["screen_states_sha256"], ss.sha256_file(p_st))

            # Fail-closed: missing answers_sha256, n_moved, or n_cut_questions MUST fail loudly
            for drop_key in ("answers_sha256", "n_moved", "n_cut_questions"):
                bad_gc = {k: v for k, v in good_gc.items() if k != drop_key}
                p_gc.write_text(json.dumps(bad_gc) + "\n", encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"Missing {drop_key} must fail"):
                    ss.build_screen_summary(p_items, p_ans, p_st, p_tm, p_gc)

            # Tampered groups_check answers_sha256 must fail loudly
            p_gc.write_text(json.dumps({**good_gc, "answers_sha256": "0" * 64}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                ss.build_screen_summary(p_items, p_ans, p_st, p_tm, p_gc)

            # Exceeding MAX_STAGE1_MOVED_ANSWERS (>4) or MAX_STAGE1_CUT_QUESTIONS (>22) forces groups_check_passed=False
            p_gc.write_text(json.dumps({**good_gc, "n_moved": 5, "n_cut_questions": 23}) + "\n", encoding="utf-8")
            out_cap = ss.build_screen_summary(p_items, p_ans, p_st, p_tm, p_gc)
            self.assertFalse(out_cap["groups_check_passed"])


if __name__ == "__main__":
    unittest.main()
