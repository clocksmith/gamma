#!/usr/bin/env python3
"""Unit & end-to-end tests for g1_v6_fit_drivers.py (v6.5; synthetic data only).

Zero hardcoded absolute local paths: set GAMMA_REPO environment variable to a Gamma git
checkout containing commit 75a72ac2c to run the live score.py::Fit tests.

Tests verified:
  - Pure-stdlib tests (under any Python):
      * Production CLI rejects removed --bundle-json, --h-npy, --part, --fit-answers-jsonl,
        --judge-answers-jsonl.
      * Pinned score.py sha256 tampering refusal.
      * verify_seal_v6() checks seal-v6.json against posted --seal-sha256 and checks
        questions, prompt, tokenizer, split, keys, and screen-folds against seal-v6.json.
      * load_and_verify_screen_folds() enforces 25x16 sealed folds, exact order, 5 per fold,
        zero related-group crossing, and rejects tampering or unbalanced folds.
  - Live numpy + pinned score.py::Fit (sha256 3d42f802) tests:
      * load_states_H() on both float32 and float16 binary fixtures.
      * Stage 1 CV5 on full N=400 (25x16 sealed folds, exact fold_train_sizes == [320]*5) ->
        screen_summary -> fail-closed stage1 gate; plus learning-curve ValueError logging (Item 12).
      * Stage 2 locked fit -> strictly blind stage2-score -> fixed-hash tamper refusal ->
        deterministic early-stop ('no_useful_gain_no_state_joined') + stage2-score loud refusal.
  - Full production CLI test (when both numpy and tokenizers are installed):
      * Runs real subprocess `g1_v6_fit_drivers.py stage1-cv5` end-to-end on real synthetic
        400-row reader artifacts (answers.jsonl, float32 states.bin + meta, questions.jsonl,
        split-1250.jsonl, screen-folds.json, keys-screen.jsonl, seal-v6.json, prompt.json,
        tokenizer.json) -> `g1_v6_screen_summary.py` -> `g1_v6_gate_and_price.py stage1`,
        AND verifies that permuting two answers fails Item 13's exact sealed-order check!
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_eval_stage2 as ev
import g1_v6_fit_drivers as fd
import g1_v6_gate_and_price as gp
import g1_v6_screen_summary as ss

try:
    import numpy as np  # type: ignore
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

try:
    from tokenizers import Tokenizer, models, pre_tokenizers  # type: ignore
    HAS_TOKENIZERS = True
except ImportError:
    HAS_TOKENIZERS = False


def _resolve_gamma_repo() -> pathlib.Path | None:
    env_val = os.environ.get("GAMMA_REPO")
    if env_val:
        p = pathlib.Path(env_val)
        return p if (p / ".git").exists() else None
    # Relative search up from this test file (zero hardcoded absolute paths)
    here = pathlib.Path(__file__).resolve().parent
    for cand in (here, here.parent, here.parent.parent, here.parent.parent.parent):
        if (cand / ".git").exists():
            return cand
    return None


def _extract_pinned_score_py(dst: pathlib.Path) -> pathlib.Path | None:
    repo = _resolve_gamma_repo()
    if repo is None:
        return None
    proc = subprocess.run(
        ["git", "-C", str(repo), "show", "75a72ac2c:projects/self_transform/word_problems/score.py"],
        capture_output=True,
    )
    if proc.returncode != 0:
        return None
    out = dst / "score.py"
    out.write_bytes(proc.stdout)
    return out


def _make_sealed_screen_folds_dict(rows: list[dict]) -> dict:
    """Build exact split_v6.py folds() JSON structure for 400 screen rows (25 blocks of 16, 5 per fold, plus reading_R)."""
    ids = [r["id"] for r in rows]
    assert len(ids) == 400
    reading = [ids[i : i + 16] for i in range(0, 400, 16)]
    order = sorted(
        range(25),
        key=lambda k: hashlib.sha256(f"20270101:v6:fold:{reading[k][0]}".encode("ascii")).hexdigest(),
    )
    fold_of = {k: pos % 5 for pos, k in enumerate(order)}
    ids_r = sorted(ids, key=lambda x: hashlib.sha256(f"20270101:v6:R:{x}".encode("ascii")).hexdigest())
    return {
        "reading_group_size": 16,
        "folds": 5,
        "reading_groups": [{"k": k, "fold": fold_of[k], "ids": grp} for k, grp in enumerate(reading)],
        "reading_R": [ids_r[k : k + 16] for k in range(0, 400, 16)],
    }


def _make_synthetic_rows_and_H(
    n: int,
    seed: int,
    state_signal: float,
    n_embd: int = 16,
    base_signal: float = 0.6,
    base_noise: float = 1.0,
):
    rng = random.Random(seed)
    rows = []
    y_wrong = []
    key_rows = []
    H = np.zeros((n, 8, n_embd), dtype=np.float32)
    for i in range(n):
        # Keep pairs strictly inside the same 16-item reading block
        grp = f"pair_{i // 2}" if (i % 16) < 2 else f"solo_{i}"
        wrong = 1 if (i % 3 == 0) else 0
        valid = (i >= 4)
        base_sig = (base_signal if wrong else -base_signal) + rng.gauss(0.0, base_noise)
        lp = [-0.8 - 0.3 * base_sig, -0.5 - 0.2 * base_sig]
        mg = [1.5 - 0.2 * base_sig, 1.2 - 0.1 * base_sig]
        en = [0.4 + 0.1 * base_sig, 0.5 + 0.1 * base_sig]
        ans_num = 10 + (i % 50)
        val_str = str(ans_num) if valid else None
        key_num = ans_num + 1 if wrong else ans_num
        rid = f"q-{seed}-{i:04d}"
        rows.append({
            "id": rid,
            "group": grp,
            "question": f"Alice has {10 + i % 7} apples and buys {2 + i % 5} more. How many apples?",
            "value": val_str,
            "logp": lp,
            "margin": mg,
            "entropy": en,
            "yes_no": -base_sig,
            "samples": [val_str] * 8,
        })
        key_rows.append({"id": rid, "key": str(key_num)})
        y_wrong.append(1 if (not valid or wrong) else 0)
        if valid:
            for layer in range(8):
                for d in range(n_embd):
                    H[i, layer, d] = rng.gauss(0.0, 1.0)
            if state_signal > 0.0:
                H[i, 7, 0] = (state_signal if wrong else -state_signal) + rng.gauss(0.0, 0.3)
                H[i, 7, 1] = (0.8 * state_signal if wrong else -0.8 * state_signal) + rng.gauss(0.0, 0.3)
    return rows, H, y_wrong, key_rows


class TestG1V6FitDrivers(unittest.TestCase):
    def test_cli_refuses_bundle_bypass_part_flag_and_duplicate_paths(self) -> None:
        script = str(pathlib.Path(__file__).parent / "g1_v6_fit_drivers.py")
        for cmd, bad_flag in (
            ("stage1-cv5", "--bundle-json"),
            ("stage1-cv5", "--h-npy"),
            ("stage1-cv5", "--part"),
            ("stage2-fit", "--bundle-json"),
            ("stage2-fit", "--part"),
            ("stage2-fit", "--fit-answers-jsonl"),
            ("stage2-fit", "--fit-states-bin"),
            ("stage2-score", "--bundle-json"),
            ("stage2-score", "--part"),
            ("stage2-score", "--judge-answers-jsonl"),
            ("stage2-score", "--judge-states-bin"),
            ("stage2-score", "--keys-jsonl"),
        ):
            proc = subprocess.run(
                [sys.executable, "-B", script, cmd, bad_flag, "x"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0, f"{cmd} must reject {bad_flag}")

    def test_pinned_score_py_rejects_tampered_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = pathlib.Path(td) / "score.py"
            bad.write_text("# tampered\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                fd.load_pinned_score_module(bad)

    def test_sealed_screen_folds_validation(self) -> None:
        rows = [{"id": f"train-{i}", "group": f"g-{i}"} for i in range(400)]
        sf_obj = _make_sealed_screen_folds_dict(rows)
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            p_sf = d / "screen-folds.json"
            p_sf.write_text(json.dumps(sf_obj), encoding="utf-8")
            sf_sha = fd.sha256_file(p_sf)
            seal = {"record": "g1_v6_split_seal", "files": {"screen-folds.json": sf_sha}}

            folds, got_sha = fd.load_and_verify_screen_folds(p_sf, seal, rows)
            self.assertEqual(got_sha, sf_sha)
            self.assertEqual(len(folds), 400)
            for f in range(5):
                self.assertEqual(folds.count(f), 80)

            # Wrong hash fails
            with self.assertRaises(ValueError):
                fd.load_and_verify_screen_folds(p_sf, {"files": {"screen-folds.json": "0" * 64}}, rows)

            # Swapped row order fails
            swapped = [rows[1], rows[0]] + rows[2:]
            with self.assertRaises(ValueError):
                fd.load_and_verify_screen_folds(p_sf, seal, swapped)

            # Unbalanced folds fail
            bad_sf = json.loads(json.dumps(sf_obj))
            bad_sf["reading_groups"][0]["fold"] = (bad_sf["reading_groups"][0]["fold"] + 1) % 5
            p_sf_bad = d / "screen-folds.json"
            p_sf_bad.write_text(json.dumps(bad_sf), encoding="utf-8")
            with self.assertRaises(ValueError):
                fd.load_and_verify_screen_folds(p_sf_bad, {"files": {"screen-folds.json": fd.sha256_file(p_sf_bad)}}, rows)

    def test_verify_seal_v6_checks_all_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            p_q = d / "questions.jsonl"
            p_pr = d / "prompt.json"
            p_tk = d / "tokenizer.json"
            p_sp = d / "split-1250.jsonl"
            p_ks = d / "keys-screen.jsonl"
            p_sf = d / "screen-folds.json"
            p_seal = d / "seal-v6.json"
            for p, txt in (
                (p_q, "q\n"), (p_pr, "{}\n"), (p_tk, "{}\n"),
                (p_sp, "sp\n"), (p_ks, "ks\n"), (p_sf, "{}\n"),
            ):
                p.write_text(txt, encoding="utf-8")
            seal_obj = {
                "record": "g1_v6_split_seal",
                "inputs": {
                    "questions.jsonl": fd.sha256_file(p_q),
                    "PROMPT": fd.sha256_file(p_pr),
                    "TOKENIZER": fd.sha256_file(p_tk),
                },
                "files": {
                    "split-1250.jsonl": fd.sha256_file(p_sp),
                    "keys-screen.jsonl": fd.sha256_file(p_ks),
                    "screen-folds.json": fd.sha256_file(p_sf),
                },
            }
            p_seal.write_text(json.dumps(seal_obj), encoding="utf-8")
            seal_sha = fd.sha256_file(p_seal)

            _seal, hashes = fd.verify_seal_v6(
                p_seal, expected_seal_sha256=seal_sha,
                questions_jsonl=p_q, split_jsonl=p_sp,
                prompt_json=p_pr, tokenizer_json=p_tk,
                keys_jsonl=p_ks, expected_keys_name="keys-screen.jsonl", screen_folds_json=p_sf,
            )
            self.assertEqual(hashes["questions_sha256"], fd.sha256_file(p_q))
            self.assertEqual(hashes["prompt_sha256"], fd.sha256_file(p_pr))
            self.assertEqual(hashes["tokenizer_sha256"], fd.sha256_file(p_tk))
            self.assertEqual(hashes["split_sha256"], fd.sha256_file(p_sp))

            # Wrong --seal-sha256 MUST fail loudly
            with self.assertRaises(ValueError):
                fd.verify_seal_v6(
                    p_seal, expected_seal_sha256="9" * 64,
                    questions_jsonl=p_q, split_jsonl=p_sp,
                    prompt_json=p_pr, tokenizer_json=p_tk,
                    keys_jsonl=p_ks, expected_keys_name="keys-screen.jsonl", screen_folds_json=p_sf,
                )

            # Tamper with keys-screen.jsonl -> caught!
            p_ks.write_text("tampered\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                fd.verify_seal_v6(
                    p_seal, expected_seal_sha256=seal_sha,
                    questions_jsonl=p_q, split_jsonl=p_sp,
                    prompt_json=p_pr, tokenizer_json=p_tk,
                    keys_jsonl=p_ks, expected_keys_name="keys-screen.jsonl", screen_folds_json=p_sf,
                )

    @unittest.skipUnless(HAS_NUMPY, "numpy not installed in this interpreter")
    def test_load_states_H_both_f32_and_f16(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            wide = 8
            ans_rows = [
                {"id": "a1", "n_question": 3, "prompt_ids": [1, 2, 3], "answer_ids": [10, 11]},
                {"id": "a2", "n_question": 2, "prompt_ids": [4, 5], "answer_ids": [12]},
            ]
            raw = np.arange(5 * 4 * wide, dtype=np.float32).reshape(5, 4, wide) * 0.01
            meta = {
                "endian": "little",
                "stages": fd.STAGES,
                "tensor_names": fd.PLACES,
                "n_embd": wide,
                "total_rows": 5,
                "items": [
                    {
                        "id": "a1",
                        "row_offset": 0,
                        "n_rows": 3,
                        "positions": [
                            {"row": 0, "kind": "last_question_token", "answer_step": -1, "pos": 2, "token_id": 3, "valid": True},
                            {"row": 1, "kind": "answer_token", "answer_step": 0, "pos": 3, "token_id": 10, "valid": True},
                            {"row": 2, "kind": "answer_token", "answer_step": 1, "pos": 4, "token_id": 11, "valid": True},
                        ],
                    },
                    {
                        "id": "a2",
                        "row_offset": 3,
                        "n_rows": 2,
                        "positions": [
                            {"row": 3, "kind": "last_question_token", "answer_step": -1, "pos": 1, "token_id": 5, "valid": True},
                            {"row": 4, "kind": "answer_token", "answer_step": 0, "pos": 2, "token_id": 12, "valid": True},
                        ],
                    },
                ],
            }
            for dt_name, np_dt in (("float32", np.float32), ("float16", np.float16)):
                p_bin = d / f"states_{dt_name}.bin"
                p_meta = d / f"states_{dt_name}.bin.meta.json"
                p_bin.write_bytes(raw.astype(np_dt).tobytes())
                p_meta.write_text(json.dumps({**meta, "dtype": dt_name}), encoding="utf-8")
                H = fd.load_states_H(p_bin, p_meta, ans_rows, [1, 0])
                self.assertEqual(H.shape, (2, 8, wide))
                self.assertTrue(np.allclose(H[0, :4], raw[0], atol=1e-3))
                self.assertTrue(np.allclose(H[0, 4:], raw[2], atol=1e-3))
                self.assertTrue(np.allclose(H[1, :4], raw[3], atol=1e-3))
                self.assertTrue(np.allclose(H[1, 4:], raw[4], atol=1e-3))

    @unittest.skipUnless(HAS_NUMPY, "numpy not installed in this interpreter")
    def test_live_pinned_score_py_stage1_400_stage2_and_early_stop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            score_py = _extract_pinned_score_py(d)
            if score_py is None:
                self.skipTest("Set GAMMA_REPO env var to Gamma git checkout to run live pinned score.py tests")

            score_mod = fd.load_pinned_score_module(score_py)
            score_sha = fd.sha256_file(score_py)
            self.assertEqual(score_sha, fd.PINNED_SCORE_PY_SHA256)

            # 1) Full N=400 Stage 1 balanced 5-fold CV (25x16 sealed folds, train=320 each) + Item 12 error logging
            rows1, H1, y1, _ = _make_synthetic_rows_and_H(400, seed=101, state_signal=2.5)
            sf_obj = _make_sealed_screen_folds_dict(rows1)
            p_sf = d / "screen-folds.json"
            p_sf.write_text(json.dumps(sf_obj), encoding="utf-8")
            seal1 = {"record": "g1_v6_split_seal", "files": {"screen-folds.json": fd.sha256_file(p_sf)}}
            folds1, sf_sha = fd.load_and_verify_screen_folds(p_sf, seal1, rows1)

            s1_items, s1_diag = fd.run_stage1_cv5(
                score_mod, rows1, H1, y1, folds1,
                expected_n_train_per_fold=320,
                screen_folds_sha256=sf_sha,
                learning_curve_sizes=(3, 160, 320),  # sz=3 triggers ValueError -> tests Item 12 error logging!
            )
            self.assertEqual(len(s1_items), 400)
            self.assertEqual(s1_diag["record_type"], "g1_v6_5_stage1_learning_curve_and_spectrum")
            self.assertEqual(s1_diag["fold_train_sizes"], [320, 320, 320, 320, 320])
            self.assertEqual(s1_diag["screen_folds_sha256"], sf_sha)
            self.assertGreater(s1_diag["fold_states_joined_count"], 0)
            # Item 12 check: failed diagnostic size sz=3 recorded error messages
            lc3 = s1_diag["learning_curve"][0]
            self.assertFalse(lc3["available"])
            self.assertTrue(len(lc3["errors"]) > 0)

            # Feed through screen_summary -> fail-closed stage1 gate
            p_s1_items = d / "s1_items.jsonl"
            p_s1_ans = d / "s1_answers.jsonl"
            p_s1_st = d / "s1_states.bin"
            p_s1_tm = d / "s1_timings.json"
            p_s1_gc = d / "s1_groups_check.json"
            p_s1_lc = d / "s1_lc.json"
            p_s1_sum = d / "s1_summary.json"
            p_s1_items.write_text("\n".join(json.dumps(x) for x in s1_items) + "\n", encoding="utf-8")
            p_s1_ans.write_text("\n".join(json.dumps({"id": r["id"], "answer_ids": [1, 2]}) for r in rows1) + "\n", encoding="utf-8")
            p_s1_st.write_bytes(b"\x00" * 32)
            p_s1_tm.write_text(json.dumps({
                "model_load_ms": 8800.0, "opening_ms": 2400.0, "yes_no_ms": 40000.0,
                "samples_ms": 30000.0, "total_ms": 11200.0 + 400 * 1300.0, "stopped_early": False,
                "counts": {"opening_calls": 1, "written_tokens": 800, "stored_state_rows": 1200, "sample_count": 3200, "yes_no_tokens": 400},
                "options": {"environment": {}}, "submit_clock": {"longest_ns": 35000000, "longest_ms": 35.0},
            }), encoding="utf-8")
            p_s1_gc.write_text(json.dumps({
                "result": "pass",
                "S": {"answers.jsonl": ss.sha256_file(p_s1_ans), "states.bin": "0" * 64, "states.bin.meta.json": "0" * 64},
                "answers_differ": ["s-000"],
                "parity": {"cut": "0" * 64, "sample": 18, "questions": 19},
            }), encoding="utf-8")
            p_s1_lc.write_text(json.dumps(s1_diag), encoding="utf-8")
            s1_sum = ss.build_screen_summary(p_s1_items, p_s1_ans, p_s1_st, p_s1_tm, p_s1_gc, learning_curve_json=p_s1_lc)
            p_s1_sum.write_text(json.dumps(s1_sum), encoding="utf-8")
            s1_gate = gp.check_stage1_futility_gate(p_s1_sum, p_s1_items, p_s1_ans, p_s1_st, p_s1_tm, p_s1_gc, learning_curve_json=p_s1_lc)
            self.assertTrue(s1_gate["pass"], s1_gate)
            self.assertTrue(s1_gate["summary_rebuilt_and_verified"])
            self.assertEqual(s1_gate["price"]["selected_stage2_n_half"], 1250)

            # 2) Stage 2 fit -> blind stage2-score -> locked eval_stage2 (with seal-v6.json + write-once opened marker)
            rows_fit, H_fit, y_fit, _ = _make_synthetic_rows_and_H(120, seed=202, state_signal=2.5)
            rows_jdg, H_jdg, _y_jdg, keys_jdg = _make_synthetic_rows_and_H(120, seed=303, state_signal=2.5)

            p_s1_gate = d / "stage1_gate.json"
            p_fit_late = d / "fit_late.json"
            p_jdg_late = d / "judge_late.json"
            p_jdg_keys = d / "keys-judge-1250.jsonl"
            p_seal = d / "seal-v6.json"
            p_s1_gate.write_text(json.dumps(s1_gate), encoding="utf-8")
            p_fit_late.write_text(json.dumps({"result": "pass"}), encoding="utf-8")
            p_jdg_late.write_text(json.dumps({"result": "pass"}), encoding="utf-8")
            p_jdg_keys.write_text("\n".join(json.dumps(x) for x in keys_jdg) + "\n", encoding="utf-8")
            ky_sha = fd.sha256_file(p_jdg_keys)
            p_seal.write_text(json.dumps({"record": "g1_v6_split_seal", "files": {"keys-judge-1250.jsonl": ky_sha}}), encoding="utf-8")
            seal_sha = fd.sha256_file(p_seal)

            common_hashes = {
                "seal_json_sha256": seal_sha,
                "split_sha256": "1" * 64,
                "questions_sha256": "2" * 64,
                "prompt_sha256": "3" * 64,
                "tokenizer_sha256": "4" * 64,
            }
            fit_hashes = {
                **common_hashes,
                "answers_sha256": "a" * 64,
                "states_sha256": "b" * 64,
                "states_meta_sha256": "c" * 64,
                "keys_sha256": "d" * 64,
            }
            jdg_hashes = {
                **common_hashes,
                "answers_sha256": "e" * 64,
                "states_sha256": "f" * 64,
                "states_meta_sha256": "0" * 64,
            }

            fit_meta = fd.run_stage2_fit(
                score_mod, score_sha, rows_fit, H_fit, y_fit,
                selected_stage2_n_half=1250,
                stage1_gate_path=p_s1_gate,
                fit_late_check_path=p_fit_late,
                loaded_hashes=fit_hashes,
                out_pkl_path=d / "frozen_fit.pkl",
                out_meta_path=d / "frozen_fit.json",
            )
            self.assertTrue(fit_meta["states_joined"])
            self.assertEqual(fit_meta["fit_states_meta_sha256"], "c" * 64)
            self.assertEqual(fit_meta["tokenizer_sha256"], "4" * 64)

            # Fixed-hash mismatch between fit and judge MUST be refused (run.py::loaded() invariant)
            with self.assertRaises(ValueError):
                fd.run_stage2_score(
                    score_mod, score_sha, d / "frozen_fit.pkl", d / "frozen_fit.json",
                    rows_jdg, H_jdg,
                    judge_late_check_path=p_jdg_late,
                    loaded_hashes={**jdg_hashes, "prompt_sha256": "9" * 64},
                    out_scores_jsonl=d / "bad_sc.jsonl",
                    out_binding_json=d / "bad_bd.json",
                )

            binding = fd.run_stage2_score(
                score_mod, score_sha, d / "frozen_fit.pkl", d / "frozen_fit.json",
                rows_jdg, H_jdg,
                judge_late_check_path=p_jdg_late,
                loaded_hashes=jdg_hashes,
                out_scores_jsonl=d / "stage2_scores.jsonl",
                out_binding_json=d / "stage2_binding.json",
            )
            self.assertEqual(binding["judge_states_meta_sha256"], "0" * 64)

            sealed_rec = {
                "selected_stage2_n_half": 1250,
                "seal_json_sha256": seal_sha,
                "keys_judge_sha256": ky_sha,
                "weights_sha256": fit_meta["weights_sha256"],
                "judge_answers_sha256": jdg_hashes["answers_sha256"],
                "judge_states_sha256": jdg_hashes["states_sha256"],
                "states_joined": True,
            }
            p_srec = d / "sealed_record.json"
            p_srec.write_text(json.dumps(sealed_rec), encoding="utf-8")
            p_open = p_seal.resolve().parent / "opened-judge"
            res = ev.evaluate_stage2_locked(
                scores_jsonl=d / "stage2_scores.jsonl",
                keys_judge_jsonl=p_jdg_keys,
                binding_json=d / "stage2_binding.json",
                sealed_record_json=p_srec,
                seal_json=p_seal,
                enforce_n_half_row_count=False,
            )
            self.assertEqual(res["primary_estimand"]["verdict"], "pass")
            self.assertEqual(res["locked_parameters"]["boot_resamples"], 4000)
            self.assertEqual(p_open.read_text(encoding="ascii"), "marks opened once\n")

            # 3) Deterministic early-stop path: strong O+T + pure-noise H -> MUST NOT join any state block
            rows_n, H_n, y_n, _ = _make_synthetic_rows_and_H(
                120, seed=404, state_signal=0.0, n_embd=96, base_signal=3.0, base_noise=0.2
            )
            es_meta = fd.run_stage2_fit(
                score_mod, score_sha, rows_n, H_n, y_n,
                selected_stage2_n_half=1250,
                stage1_gate_path=p_s1_gate,
                fit_late_check_path=p_fit_late,
                loaded_hashes=fit_hashes,
                out_pkl_path=d / "frozen_es.pkl",
                out_meta_path=d / "frozen_es.json",
                out_early_stop_verdict_path=d / "early_stop_verdict.json",
            )
            self.assertFalse(es_meta["states_joined"])
            es_v = json.loads((d / "early_stop_verdict.json").read_text(encoding="utf-8"))
            self.assertEqual(es_v["primary_estimand"]["verdict"], "no_useful_gain_no_state_joined")
            with self.assertRaises(ValueError):
                fd.run_stage2_score(
                    score_mod, score_sha, d / "frozen_es.pkl", d / "frozen_es.json",
                    rows_jdg, H_jdg,
                    judge_late_check_path=p_jdg_late,
                    loaded_hashes=jdg_hashes,
                    out_scores_jsonl=d / "should_not_exist.jsonl",
                    out_binding_json=d / "should_not_exist.json",
                )

    @unittest.skipUnless(HAS_NUMPY and HAS_TOKENIZERS, "requires numpy and tokenizers")
    def test_reader_stop_ids_end_an_answer_or_a_sample(self) -> None:
        """Erratum 4: an ending on any token that the reader stops on parses as ended; every other ending still refuses."""
        self.assertEqual(fd.READER_STOP_IDS, {199999, 200006, 200010})
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            score_py = _extract_pinned_score_py(d)
            if score_py is None:
                self.skipTest("Set GAMMA_REPO env var to Gamma git checkout to run live CLI test")
            score_mod = fd.load_pinned_score_module(score_py)
            vocab = {x: i for i, x in enumerate(["<unk>", "<eos>", "Q:", "How", "many?", "A:", "42"])}
            tok = Tokenizer(models.WordLevel(vocab=vocab, unk_token="<unk>"))
            tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
            tok.add_special_tokens(["<eos>"])
            tok.save(str(d / "tokenizer.json"))
            (d / "prompt.json").write_text(json.dumps({"opening_text": "Q:", "question_suffix_text": " A:", "stop_tokens": ["<eos>"], "sample_count": 8}), encoding="utf-8")
            (d / "questions.jsonl").write_text(json.dumps({"id": "a", "question": "How many?"}) + "\n", encoding="utf-8")
            (d / "split.jsonl").write_text(json.dumps({"id": "a", "group": "g", "part": "fit", "block": 0}) + "\n", encoding="utf-8")
            p_ids, wide = [2, 3, 4, 5], 4

            def load(answer: list[int], sample: list[int], a_reason: str = "stop_token", s_reason: str = "stop_token") -> Any:
                draw = [{"sample_idx": k, "seed": fd._sample_seed("a", k, score_mod.SEED), "token_ids": [6, 1], "text": "42", "stop_reason": "eos"} for k in range(8)]
                draw[3].update(token_ids=sample, stop_reason=s_reason)
                row = {"id": "a", "faults": {}, "prompt_ids": p_ids, "n_question": 4, "answer_ids": answer, "answer_text": "42", "stop_reason": a_reason,
                       "generated": [{"token": t, "pos": j, "logp": -0.5, "margin": 1.0, "entropy": 0.5} for j, t in enumerate(answer)], "yes_no": {"log_odds": 0.5}, "samples": draw}
                pos = [{"row": 0, "kind": "last_question_token", "answer_step": -1, "pos": 3, "token_id": 5, "valid": True}] + [
                    {"row": 1 + j, "kind": "answer_token", "answer_step": j, "pos": 4 + j, "token_id": t, "valid": True} for j, t in enumerate(answer)]
                (d / "answers.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
                (d / "states.bin").write_bytes(np.arange(len(pos) * 4 * wide, dtype=np.float32).tobytes())
                (d / "meta.json").write_text(json.dumps({"dtype": "float32", "endian": "little", "stages": fd.STAGES, "tensor_names": fd.PLACES, "n_embd": wide,
                                                         "total_rows": len(pos), "items": [{"id": "a", "row_offset": 0, "n_rows": len(pos), "positions": pos}]}), encoding="utf-8")
                rows, H, _ = fd.load_reader_split(score_mod, answers_jsonl=d / "answers.jsonl", states_bin=d / "states.bin", states_meta_json=d / "meta.json", questions_jsonl=d / "questions.jsonl",
                                                  split_jsonl=d / "split.jsonl", part_name="fit", prompt_json=d / "prompt.json", tokenizer_json=d / "tokenizer.json")
                return rows, H.tolist()

            control = load([6, 1], [6, 1], "eos", "eos")
            self.assertEqual((control[0][0]["value"], control[0][0]["samples"]), ("42", ["42"] * 8))
            for stop in sorted(fd.READER_STOP_IDS):
                self.assertEqual(load([6, 1], [6, stop]), control)
                self.assertEqual(load([6, stop], [6, 1]), control)
            for name, bad in (("outside the set", [6, 199998]), ("in the middle", [6, 199999, 1]), ("no end at all", [6])):
                with self.assertRaisesRegex(ValueError, "text, tokens and stop_reason disagree", msg=name):
                    load([6, 1], bad)
                with self.assertRaisesRegex(ValueError, "text, tokens and stop_reason disagree", msg=name):
                    load(bad, [6, 1])
            with self.assertRaisesRegex(ValueError, "text, tokens and stop_reason disagree"):
                load([6, 1], [6, 199999], s_reason="max_tokens")

    @unittest.skipUnless(HAS_NUMPY and HAS_TOKENIZERS, "requires numpy and tokenizers")
    def test_real_production_cli_stage1_cv5_with_sealed_order_and_tokenizer(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            score_py = _extract_pinned_score_py(d)
            if score_py is None:
                self.skipTest("Set GAMMA_REPO env var to Gamma git checkout to run live CLI test")
            score_mod = fd.load_pinned_score_module(score_py)

            # Build tiny real WordLevel tokenizer saved as tokenizer.json
            vocab = {
                "<unk>": 0, "<eos>": 1, "Q:": 2, "Alice": 3, "has": 4, "apples": 5, "A:": 6,
            }
            for num in range(10, 80):
                vocab[str(num)] = len(vocab)
            tok = Tokenizer(models.WordLevel(vocab=vocab, unk_token="<unk>"))
            tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
            tok.add_special_tokens(["<eos>"])
            p_tok = d / "tokenizer.json"
            tok.save(str(p_tok))

            prompt_obj = {
                "opening_text": "Q:",
                "question_suffix_text": " A:",
                "stop_tokens": ["<eos>"],
                "sample_count": 8,
            }
            p_prompt = d / "prompt.json"
            p_prompt.write_text(json.dumps(prompt_obj), encoding="utf-8")

            rng = random.Random(777)
            n = 400
            wide = 16
            q_rows = []
            sp_rows = []
            k_rows = []
            ans_rows = []
            meta_items = []
            state_rows_raw = []
            row_offset = 0
            eos_id = tok.token_to_id("<eos>")

            for i in range(n):
                rid = f"train-{i}"
                grp = f"pair-{i // 2}" if (i % 16) < 2 else f"solo-{i}"
                wrong = 1 if (i % 3 == 0) else 0
                ans_num = 10 + (i % 50)
                key_num = ans_num + 1 if wrong else ans_num
                q_text = f"Alice has {10 + (i % 7)} apples"
                q_rows.append({"id": rid, "question": q_text})
                sp_rows.append({"id": rid, "group": grp, "part": "screen", "block": i // 16})
                k_rows.append({"id": rid, "key": str(key_num)})

                p_ids = tok.encode("Q:", add_special_tokens=False).ids + tok.encode(q_text + " A:", add_special_tokens=False).ids
                num_tid = tok.token_to_id(str(ans_num))
                a_ids = [num_tid, eos_id]
                base_sig = (0.6 if wrong else -0.6) + rng.gauss(0.0, 1.0)
                gen = [
                    {"token": num_tid, "pos": 0, "logp": -0.8 - 0.3 * base_sig, "margin": 1.5 - 0.2 * base_sig, "entropy": 0.4 + 0.1 * base_sig},
                    {"token": eos_id, "pos": 1, "logp": -0.5 - 0.2 * base_sig, "margin": 1.2 - 0.1 * base_sig, "entropy": 0.5 + 0.1 * base_sig},
                ]
                samps = [
                    {"sample_idx": k, "seed": fd._sample_seed(rid, k, score_mod.SEED), "token_ids": a_ids, "text": str(ans_num), "stop_reason": "eos"}
                    for k in range(8)
                ]
                ans_rows.append({
                    "id": rid,
                    "faults": {},
                    "prompt_ids": p_ids,
                    "n_question": len(p_ids),
                    "answer_ids": a_ids,
                    "answer_text": str(ans_num),
                    "stop_reason": "eos",
                    "generated": gen,
                    "yes_no": {"log_odds": -base_sig},
                    "samples": samps,
                })
                positions = [
                    {"row": row_offset, "kind": "last_question_token", "answer_step": -1, "pos": len(p_ids) - 1, "token_id": p_ids[-1], "valid": True},
                    {"row": row_offset + 1, "kind": "answer_token", "answer_step": 0, "pos": len(p_ids), "token_id": num_tid, "valid": True},
                    {"row": row_offset + 2, "kind": "answer_token", "answer_step": 1, "pos": len(p_ids) + 1, "token_id": eos_id, "valid": True},
                ]
                meta_items.append({"id": rid, "row_offset": row_offset, "n_rows": 3, "positions": positions})
                row_offset += 3

                # 3 rows of [4, wide] float32 states; plant signal on answer_step=0, stage 3 (final)
                st_q = np.array([[rng.gauss(0, 1) for _ in range(wide)] for _ in range(4)], dtype=np.float32)
                st_d = np.array([[rng.gauss(0, 1) for _ in range(wide)] for _ in range(4)], dtype=np.float32)
                st_d[3, 0] = (2.5 if wrong else -2.5) + rng.gauss(0.0, 0.3)
                st_d[3, 1] = (2.0 if wrong else -2.0) + rng.gauss(0.0, 0.3)
                st_e = np.zeros((4, wide), dtype=np.float32)
                state_rows_raw.extend([st_q, st_d, st_e])

            p_q = d / "questions.jsonl"
            p_sp = d / "split-1250.jsonl"
            p_ks = d / "keys-screen.jsonl"
            p_ans = d / "answers.jsonl"
            p_st = d / "states.bin"
            p_stm = d / "states.bin.meta.json"
            p_sf = d / "screen-folds.json"
            p_seal = d / "seal-v6.json"

            p_q.write_text("\n".join(json.dumps(x) for x in q_rows) + "\n", encoding="utf-8")
            p_sp.write_text("\n".join(json.dumps(x) for x in sp_rows) + "\n", encoding="utf-8")
            p_ks.write_text("\n".join(json.dumps(x) for x in k_rows) + "\n", encoding="utf-8")
            p_ans.write_text("\n".join(json.dumps(x) for x in ans_rows) + "\n", encoding="utf-8")
            p_st.write_bytes(np.stack(state_rows_raw, axis=0).astype(np.float32).tobytes())
            p_stm.write_text(json.dumps({
                "dtype": "float32", "endian": "little", "stages": fd.STAGES,
                "tensor_names": fd.PLACES, "n_embd": wide, "total_rows": row_offset, "items": meta_items,
            }), encoding="utf-8")
            p_sf.write_text(json.dumps(_make_sealed_screen_folds_dict(sp_rows)), encoding="utf-8")
            p_seal.write_text(json.dumps({
                "record": "g1_v6_split_seal",
                "inputs": {
                    "questions.jsonl": fd.sha256_file(p_q),
                    "PROMPT": fd.sha256_file(p_prompt),
                    "TOKENIZER": fd.sha256_file(p_tok),
                },
                "files": {
                    "split-1250.jsonl": fd.sha256_file(p_sp),
                    "keys-screen.jsonl": fd.sha256_file(p_ks),
                    "screen-folds.json": fd.sha256_file(p_sf),
                },
            }), encoding="utf-8")

            script_fd = str(pathlib.Path(__file__).parent / "g1_v6_fit_drivers.py")
            seal_sha_cli = fd.sha256_file(p_seal)
            p_out_items = d / "out_screen_items.jsonl"
            p_out_lc = d / "out_lc.json"
            proc = subprocess.run(
                [
                    sys.executable, "-B", script_fd, "stage1-cv5",
                    "--score-py", str(score_py),
                    "--seal-json", str(p_seal),
                    "--seal-sha256", seal_sha_cli,
                    "--answers-jsonl", str(p_ans),
                    "--states-bin", str(p_st),
                    "--states-meta-json", str(p_stm),
                    "--questions-jsonl", str(p_q),
                    "--split-jsonl", str(p_sp),
                    "--prompt-json", str(p_prompt),
                    "--tokenizer-json", str(p_tok),
                    "--keys-jsonl", str(p_ks),
                    "--screen-folds-json", str(p_sf),
                    "--out-items-jsonl", str(p_out_items),
                    "--out-learning-curve-json", str(p_out_lc),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"stage1-cv5 CLI failed: {proc.stderr}")
            lc_out = json.loads(p_out_lc.read_text(encoding="utf-8"))
            self.assertEqual(lc_out["fold_train_sizes"], [320, 320, 320, 320, 320])
            self.assertEqual(lc_out["screen_folds_sha256"], fd.sha256_file(p_sf))

            # Wrong --seal-sha256 MUST fail on CLI
            proc_bad_seal = subprocess.run(
                [
                    sys.executable, "-B", script_fd, "stage1-cv5",
                    "--score-py", str(score_py),
                    "--seal-json", str(p_seal),
                    "--seal-sha256", "0" * 64,
                    "--answers-jsonl", str(p_ans),
                    "--states-bin", str(p_st),
                    "--states-meta-json", str(p_stm),
                    "--questions-jsonl", str(p_q),
                    "--split-jsonl", str(p_sp),
                    "--prompt-json", str(p_prompt),
                    "--tokenizer-json", str(p_tok),
                    "--keys-jsonl", str(p_ks),
                    "--screen-folds-json", str(p_sf),
                    "--out-items-jsonl", str(d / "never_seal1.jsonl"),
                    "--out-learning-curve-json", str(d / "never_seal2.json"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc_bad_seal.returncode, 0, "Wrong --seal-sha256 must be rejected")

            # Permuting two answers in answers.jsonl MUST be rejected
            p_ans_bad = d / "answers_swapped.jsonl"
            swapped_ans = [ans_rows[1], ans_rows[0]] + ans_rows[2:]
            p_ans_bad.write_text("\n".join(json.dumps(x) for x in swapped_ans) + "\n", encoding="utf-8")
            proc_bad = subprocess.run(
                [
                    sys.executable, "-B", script_fd, "stage1-cv5",
                    "--score-py", str(score_py),
                    "--seal-json", str(p_seal),
                    "--seal-sha256", seal_sha_cli,
                    "--answers-jsonl", str(p_ans_bad),
                    "--states-bin", str(p_st),
                    "--states-meta-json", str(p_stm),
                    "--questions-jsonl", str(p_q),
                    "--split-jsonl", str(p_sp),
                    "--prompt-json", str(p_prompt),
                    "--tokenizer-json", str(p_tok),
                    "--keys-jsonl", str(p_ks),
                    "--screen-folds-json", str(p_sf),
                    "--out-items-jsonl", str(d / "never1.jsonl"),
                    "--out-learning-curve-json", str(d / "never2.json"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc_bad.returncode, 0, "Swapped sealed reading order must be rejected")


if __name__ == "__main__":
    unittest.main()
