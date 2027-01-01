#!/usr/bin/env python3
"""G1 v6.5 Stage 0 (Practice Parity + Clean Price) and Stage 1 (400-Screen Exactness + Futility) Gates.

Enforces fail-closed Stage 0 and Stage 1 qualification and futility-only stop bars:
  - Stage 0 (practice questions ONLY, BEFORE reading any of the 400):
      1. Parity gate against fresh Jupiter CPU score along chip's path
         (pkg16/old_reader_cpu.py --mode score --states-dtype f32) under ALL UNCHANGED frozen
         logit/yes-no/state limits (states.dtype == 'float32').
      2. Clean price gate WITHOUT GGML_SCHED_DEBUG, WITH full rivals (--yes-no and --samples 8 verified
         directly from timings['counts']), WITH longest_submit_ms REQUIRED and <= 500.0 ms (missing or
         null FAILS; stopped_early must be False), and WITH n_questions derived directly from the bound
         clean-timing answers JSONL (NEVER trusted as a CLI integer) and cross-checked against
         timings['counts']. Stage 2 projects 2 * N_half + 2 * late_n(N_half) chip questions across 4 starts <= 60.0 min.
  - Stage 1 (400-question screen ONLY after Stage 0 passes; practice group 1 & 400 excluded from Stage 2):
      Fail-closed verification:
        1. Requires --screen-items-jsonl and verifies ALL bound SHA-256 digests against disk files,
           including screen_items_sha256, screen_answers_sha256, screen_states_sha256,
           screen_timings_sha256, groups_check_sha256 (and learning_curve_sha256 when present).
        2. Requires empirical_p_invalid (no default 0.0 fallback).
        3. Independently rebuilds the screen summary by calling g1_v6_screen_summary.build_screen_summary()
           directly from the bound files and requires an EXACT match against screen_summary_path!
        4. Enforces all frozen exactness and futility-only stop bars directly from the rebuilt summary.

Python 3 stdlib only. Pure ASCII.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_screen_summary as ss

# Frozen parity limits from fast-reader-gate.py -- 100% UNCHANGED
FROZEN_LOGIT_LIMITS: dict[str, Any] = {
    "median_abs_dlogp": 0.001,
    "p99_abs_dlogp": 0.01,
    "large_error_limit": 0.01,
    "tie_raw_margin": 0.01,
    "yes_no_odds_limit": 0.02,
    "yes_no_logp_limit": 0.01,
    "tv_limit": 0.01,
    "p99_method": "nearest_rank",
}

FROZEN_STATES_LIMITS: dict[str, Any] = {
    "max_rel_l2": 0.01,
    "token_median_max_abs": 0.001,
    "token_p99_max_abs": 0.01,
    "token_max_abs": 0.05,
}

GROUP_SIZE_G = 16
REQUIRED_SAMPLES_PER_Q = 8
STAGE2_BUDGET_MS = 3_600_000.0  # 60.0 minutes (this plan's per-experiment room)
STAGE2_STARTS = 4               # fit, fit-late, judge, judge-late
STAGE2_MIN_N_HALF = 1250        # 2,500 main + 100 late.py = 2,600 Stage 2 chip questions
STAGE2_MAX_N_HALF = 1400        # 2,800 main + 112 late.py = 2,912 Stage 2 chip questions
MAX_SUBMIT_LIMIT_MS = 500.0     # qualify's "every submission under 500 ms" (Jupiter chip-safety rule)

# Frozen Stage 1 futility-only bars (calibrated in screen400_calib.jsonl)
STAGE1_EXPECTED_N = 400
STAGE1_MIN_P_WRONG = 0.12
STAGE1_MAX_P_WRONG = 0.60
STAGE1_MAX_P_INVALID = 0.05
STAGE1_MIN_ORACLE_GRID_HEADROOM = 0.080
STAGE1_FUTILITY_MAX_CV_GRID = 0.000
STAGE1_FUTILITY_MAX_CV_DAUC = 0.000


def late_reread_count(n_half: int, group_size: int = GROUP_SIZE_G) -> int:
    if n_half < 3 * group_size:
        raise ValueError(f"n_half={n_half} has fewer than 3 whole groups of size {group_size}")
    return 3 * group_size + (n_half % group_size)


def stage2_total_chip_questions(n_half: int, group_size: int = GROUP_SIZE_G) -> int:
    return 2 * n_half + 2 * late_reread_count(n_half, group_size)


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl_rows(path: pathlib.Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _require_finite_prob(val: Any, label: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"Missing or non-numeric required field {label}: {val!r}")
    f = float(val)
    if not math.isfinite(f) or f < 0.0 or f > 1.0:
        raise ValueError(f"Out-of-range required probability {label}: {f!r}")
    return f


def verify_timings_match_answers(timings: dict[str, Any], answer_rows: list[dict[str, Any]]) -> int:
    """Bind timings.json directly to answer_rows (never trust a CLI question count)."""
    n = len(answer_rows)
    if n <= 0:
        raise ValueError("Bound timing answers JSONL has 0 rows")
    ids = [r["id"] for r in answer_rows]
    if len(set(ids)) != n:
        raise ValueError("Duplicate question IDs in bound timing answers JSONL")

    if timings.get("stopped_early") is not False:
        raise ValueError(f"Timings must have stopped_early == false, got {timings.get('stopped_early')!r}")

    counts = timings.get("counts")
    if not isinstance(counts, dict):
        raise ValueError("Timings missing 'counts' object")

    exp_written = sum(len(r["answer_ids"]) for r in answer_rows)
    exp_state_rows = sum(1 + len(r["answer_ids"]) for r in answer_rows)
    exp_samples = REQUIRED_SAMPLES_PER_Q * n

    got_written = counts.get("written_tokens")
    got_state_rows = counts.get("stored_state_rows")
    got_samples = counts.get("sample_count")
    got_yn = counts.get("yes_no_tokens")

    if got_written != exp_written:
        raise ValueError(f"Timings written_tokens ({got_written}) != answers sum ({exp_written})")
    if got_state_rows != exp_state_rows:
        raise ValueError(f"Timings stored_state_rows ({got_state_rows}) != answers 1+written sum ({exp_state_rows})")
    if got_samples != exp_samples:
        raise ValueError(f"Timings sample_count ({got_samples}) != {REQUIRED_SAMPLES_PER_Q} * n ({exp_samples}); full samples=8 required")
    if not isinstance(got_yn, int) or isinstance(got_yn, bool) or got_yn < n:
        raise ValueError(f"Timings yes_no_tokens ({got_yn}) < n ({n}); full yes_no rival required")
    return n


def evaluate_price(timings: dict[str, Any], answer_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute full-rival price (with yes_no, samples=8, late.py re-reads) bound directly to answer_rows."""
    n_questions = verify_timings_match_answers(timings, answer_rows)

    counts = timings["counts"]
    if counts.get("opening_calls") != 1:
        raise ValueError(f"Expected shared opening_calls == 1, got {counts.get('opening_calls')!r}")

    opts = timings.get("options") or {}
    env = opts.get("environment") or {}
    if env.get("GGML_SCHED_DEBUG"):
        raise ValueError(f"Clean timing must NOT have GGML_SCHED_DEBUG set (got {env.get('GGML_SCHED_DEBUG')!r})")

    # longest_submit_ms MUST be present, numeric, finite, >= 0, and <= 500.0 ms
    submit_clock = timings.get("submit_clock")
    if not isinstance(submit_clock, dict) or "longest_submit_ms" not in submit_clock:
        raise ValueError("Timings missing required submit_clock.longest_submit_ms (cannot pass without submit clock)")
    raw_sub = submit_clock["longest_submit_ms"]
    if isinstance(raw_sub, bool) or not isinstance(raw_sub, (int, float)) or not math.isfinite(float(raw_sub)) or float(raw_sub) < 0.0:
        raise ValueError(f"Invalid submit_clock.longest_submit_ms: {raw_sub!r}")
    longest_submit_ms = float(raw_sub)
    submit_ok = longest_submit_ms <= MAX_SUBMIT_LIMIT_MS

    once_ms = float(timings["model_load_ms"]) + float(timings["opening_ms"])
    total_ms = float(timings["total_ms"])
    samples_ms = float(timings.get("samples_ms", 0.0))
    yes_no_ms = float(timings.get("yes_no_ms", 0.0))
    if once_ms < 0.0 or total_ms <= once_ms:
        raise ValueError(f"Invalid timings: total_ms={total_ms} <= once_ms={once_ms}")

    full_ms_per_q = (total_ms - once_ms) / float(n_questions)
    bare_ms_per_q = (total_ms - once_ms - samples_ms - yes_no_ms) / float(n_questions)
    if not (0.0 < bare_ms_per_q <= full_ms_per_q):
        raise ValueError(f"Inconsistent per-question timings: bare={bare_ms_per_q}, full={full_ms_per_q}")

    q_1250 = stage2_total_chip_questions(STAGE2_MIN_N_HALF)  # 2,600
    q_1400 = stage2_total_chip_questions(STAGE2_MAX_N_HALF)  # 2,912

    proj_1250_ms = STAGE2_STARTS * once_ms + float(q_1250) * full_ms_per_q
    proj_1400_ms = STAGE2_STARTS * once_ms + float(q_1400) * full_ms_per_q
    allowed_1250_ms_per_q = (STAGE2_BUDGET_MS - STAGE2_STARTS * once_ms) / float(q_1250)
    allowed_1400_ms_per_q = (STAGE2_BUDGET_MS - STAGE2_STARTS * once_ms) / float(q_1400)

    fits_1400 = (proj_1400_ms <= STAGE2_BUDGET_MS) and submit_ok
    fits_1250 = (proj_1250_ms <= STAGE2_BUDGET_MS) and submit_ok
    if fits_1400:
        selected_n_half = STAGE2_MAX_N_HALF
        verdict = "pass_n_half_1400"
    elif fits_1250:
        selected_n_half = STAGE2_MIN_N_HALF
        verdict = "pass_n_half_1250"
    else:
        selected_n_half = 0
        verdict = "stop_over_60min_or_submit_breach"

    return {
        "n_measured": int(n_questions),
        "once_ms": round(once_ms, 2),
        "stage2_starts_incl_late": int(STAGE2_STARTS),
        "stage2_questions_n1250_incl_late": int(q_1250),
        "stage2_questions_n1400_incl_late": int(q_1400),
        "full_ms_per_q": round(full_ms_per_q, 2),
        "bare_ms_per_q": round(bare_ms_per_q, 2),
        "allowed_1250_ms_per_q": round(allowed_1250_ms_per_q, 2),
        "allowed_1400_ms_per_q": round(allowed_1400_ms_per_q, 2),
        "projected_n1250_incl_late_minutes": round(proj_1250_ms / 60000.0, 2),
        "projected_n1400_incl_late_minutes": round(proj_1400_ms / 60000.0, 2),
        "submit_limit_ms": MAX_SUBMIT_LIMIT_MS,
        "longest_submit_ms": round(longest_submit_ms, 2),
        "submit_ok": bool(submit_ok),
        "fits_full_rivals_n1250": bool(fits_1250),
        "fits_full_rivals_n1400": bool(fits_1400),
        "selected_stage2_n_half": int(selected_n_half),
        "verdict": verdict,
    }


def check_stage0_gate(
    parity_report_path: pathlib.Path,
    cand_jsonl: pathlib.Path,
    ref_jsonl: pathlib.Path,
    group1_jsonl: pathlib.Path,
    clean_timings_path: pathlib.Path,
    clean_timing_answers_jsonl: pathlib.Path,
) -> dict[str, Any]:
    """Enforce Stage 0 parity (float32 states, unchanged limits) + clean full-rival price bound to answers."""
    errors: list[str] = []
    rep = json.loads(parity_report_path.read_text(encoding="utf-8"))
    if rep.get("status") != "pass" or rep.get("pass") is not True:
        errors.append(f"Parity report did not pass: status={rep.get('status')!r}, pass={rep.get('pass')!r}")
    if rep.get("limits") != FROZEN_LOGIT_LIMITS:
        errors.append("Parity report logit limits do not match FROZEN_LOGIT_LIMITS")
    states = rep.get("states") or {}
    if states.get("pass") is not True:
        errors.append("States parity did not pass")
    if states.get("limits") != FROZEN_STATES_LIMITS:
        errors.append("States parity limits do not match FROZEN_STATES_LIMITS")
    if states.get("dtype") != "float32":
        errors.append(f"Stage 0 requires float32 states dump parity, got states.dtype={states.get('dtype')!r}")
    if rep.get("cand_sha256") != sha256_file(cand_jsonl):
        errors.append("Parity report cand_sha256 does not match cand_jsonl")
    if rep.get("ref_sha256") != sha256_file(ref_jsonl):
        errors.append("Parity report ref_sha256 does not match ref_jsonl")

    g1_rows = load_jsonl_rows(group1_jsonl)
    c_rows = load_jsonl_rows(cand_jsonl)
    r_rows = load_jsonl_rows(ref_jsonl)
    t_rows = load_jsonl_rows(clean_timing_answers_jsonl)
    g1_ids = [r["id"] for r in g1_rows]
    if not g1_ids or not (g1_ids == [r["id"] for r in c_rows] == [r["id"] for r in r_rows]):
        errors.append("Question IDs/order mismatch across group1, ref, and cand")
    if [r["id"] for r in t_rows] != g1_ids:
        errors.append("Clean timing answers JSONL does not match practice group 1 IDs/order")
    if [(r["id"], r["answer_ids"]) for r in t_rows] != [(r["id"], r["answer_ids"]) for r in c_rows]:
        errors.append("Clean timing run answer_ids differ from Stage 0 parity cand_jsonl")

    timings = json.loads(clean_timings_path.read_text(encoding="utf-8"))
    try:
        price = evaluate_price(timings, t_rows)
    except ValueError as exc:
        price = {"verdict": "stop_invalid_timings", "error": str(exc), "fits_full_rivals_n1250": False, "selected_stage2_n_half": 0}
        errors.append(f"Clean timing check failed: {exc}")
    else:
        if not price["fits_full_rivals_n1250"]:
            errors.append(
                f"Full rivals (+ late.py re-reads) do not fit N_half=1,250 in 60.0 min or breached 500 ms submit limit "
                f"(projected_n1250_incl_late_minutes={price['projected_n1250_incl_late_minutes']}, submit_ok={price['submit_ok']}); "
                "400 stay unread and any narrowing question goes back to owner"
            )

    passed = len(errors) == 0
    return {
        "record_type": "g1_v6_5_stage0_gate",
        "pass": passed,
        "result": "pass" if passed else "stop",
        "n_practice_questions": len(g1_ids),
        "parity_report_sha256": sha256_file(parity_report_path),
        "clean_timings_sha256": sha256_file(clean_timings_path),
        "clean_timing_answers_sha256": sha256_file(clean_timing_answers_jsonl),
        "price": price,
        "errors": errors,
    }


def check_stage1_futility_gate(
    screen_summary_path: pathlib.Path,
    screen_items_jsonl: pathlib.Path,
    screen_answers_jsonl: pathlib.Path,
    screen_states_bin: pathlib.Path,
    screen_timings_path: pathlib.Path,
    groups_check_json: pathlib.Path,
    learning_curve_json: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Enforce fail-closed Stage 1 (400-screen) exactness + futility-only stop bars."""
    stop_reasons: list[str] = []
    screen_summary = json.loads(screen_summary_path.read_text(encoding="utf-8"))
    timings = json.loads(screen_timings_path.read_text(encoding="utf-8"))
    answer_rows = load_jsonl_rows(screen_answers_jsonl)
    gchk = json.loads(groups_check_json.read_text(encoding="utf-8"))

    # Verify ALL bound hashes including screen_items_sha256
    bh = screen_summary.get("bound_hashes")
    if not isinstance(bh, dict):
        stop_reasons.append("binding_missing: screen_summary missing bound_hashes")
    else:
        hash_pairs: list[tuple[str, pathlib.Path]] = [
            ("screen_items_sha256", screen_items_jsonl),
            ("screen_answers_sha256", screen_answers_jsonl),
            ("screen_states_sha256", screen_states_bin),
            ("screen_timings_sha256", screen_timings_path),
            ("groups_check_sha256", groups_check_json),
        ]
        if learning_curve_json is not None:
            hash_pairs.append(("learning_curve_sha256", learning_curve_json))
        for key, path in hash_pairs:
            actual = sha256_file(path)
            if bh.get(key) != actual:
                stop_reasons.append(f"binding_mismatch_{key}: summary={bh.get(key)!r} != file={actual}")

    # Require empirical_p_invalid explicitly in screen_summary (no 0.0 default)
    if "empirical_p_invalid" not in screen_summary:
        stop_reasons.append("missing_required_field: screen_summary missing empirical_p_invalid")

    # Independently rebuild the summary from bound files and require EXACT match
    if screen_summary.get("learning_curve_and_spectrum_diagnostic") is not None and learning_curve_json is None:
        stop_reasons.append("learning_curve_json_required_to_verify_summary")

    rebuilt: dict[str, Any] | None = None
    try:
        rebuilt = ss.build_screen_summary(
            screen_items_jsonl,
            screen_answers_jsonl,
            screen_states_bin,
            screen_timings_path,
            groups_check_json,
            learning_curve_json=learning_curve_json,
        )
    except ValueError as exc:
        stop_reasons.append(f"summary_rebuild_failed: {exc}")
    else:
        if rebuilt != screen_summary:
            all_keys = sorted(set(rebuilt.keys()) | set(screen_summary.keys()))
            diff_keys = [k for k in all_keys if rebuilt.get(k) != screen_summary.get(k)]
            stop_reasons.append(f"summary_rebuild_mismatch: differing_keys={diff_keys}")

    # Use independently rebuilt summary whenever available (never trust unverified JSON numbers)
    src = rebuilt if rebuilt is not None else screen_summary

    n_screen = int(src["n_screen"])
    if n_screen != STAGE1_EXPECTED_N or len(answer_rows) != STAGE1_EXPECTED_N:
        stop_reasons.append(f"n_screen_mismatch: summary={n_screen}, answers={len(answer_rows)}, expected={STAGE1_EXPECTED_N}")

    # Bar 0: Carried-over groups.py neighbour-independence & CPU sample/diff parity check
    g_pass_file = (gchk.get("result") == "pass") or (gchk.get("pass") is True)
    if src.get("groups_check_passed") is not True or not g_pass_file:
        stop_reasons.append(
            f"bar0_groups_exactness_failed: summary={src.get('groups_check_passed')!r}, file_pass={g_pass_file}"
        )

    # Bar 1: Clean 400-item measured price bound directly to screen_answers_jsonl
    try:
        price = evaluate_price(timings, answer_rows)
    except ValueError as exc:
        price = {"verdict": "stop_invalid_timings", "error": str(exc), "fits_full_rivals_n1250": False, "selected_stage2_n_half": 0}
        stop_reasons.append(f"bar1_price_invalid: {exc}")
    else:
        if not price["fits_full_rivals_n1250"]:
            stop_reasons.append(
                f"bar1_price_or_submit_failed: projected_n1250_incl_late_minutes={price['projected_n1250_incl_late_minutes']}, "
                f"submit_ok={price['submit_ok']} (narrowing rivals requires owner decision)"
            )

    # Bar 2: Wrong-answer share in [0.12, 0.60], invalid share <= 0.05, oracle headroom >= 0.080
    p_wrong = _require_finite_prob(src.get("empirical_p_wrong"), "empirical_p_wrong")
    p_invalid: float | None = None
    try:
        p_invalid = _require_finite_prob(src.get("empirical_p_invalid"), "empirical_p_invalid")
    except ValueError as exc:
        stop_reasons.append(f"bar2_p_invalid_missing_or_invalid: {exc}")

    oracle_headroom = float(src["empirical_oracle_grid_headroom_above_ot"])
    if p_wrong < STAGE1_MIN_P_WRONG:
        stop_reasons.append(f"bar2_p_wrong_too_low: {p_wrong:.4f} < {STAGE1_MIN_P_WRONG}")
    if p_wrong > STAGE1_MAX_P_WRONG:
        stop_reasons.append(f"bar2_p_wrong_too_high: {p_wrong:.4f} > {STAGE1_MAX_P_WRONG}")
    if p_invalid is not None and p_invalid > STAGE1_MAX_P_INVALID:
        stop_reasons.append(f"bar2_p_invalid_too_high: {p_invalid:.4f} > {STAGE1_MAX_P_INVALID}")
    if oracle_headroom < STAGE1_MIN_ORACLE_GRID_HEADROOM:
        stop_reasons.append(
            f"bar2_oracle_headroom_too_low: {oracle_headroom:.4f} < {STAGE1_MIN_ORACLE_GRID_HEADROOM}"
        )

    # Bar 3: Whole-group 5-fold cross-fitted learning curve inside the 400 (n_train=320)
    cv_grid = float(src["cv5_n320_grid_lead_vs_ot"])
    cv_dauc = float(src["cv5_n320_dauc_vs_ot"])
    if cv_grid <= STAGE1_FUTILITY_MAX_CV_GRID and cv_dauc <= STAGE1_FUTILITY_MAX_CV_DAUC:
        stop_reasons.append(
            f"bar3_cv_futility: cv5_n320_grid_lead_vs_ot={cv_grid:.5f} <= 0.000 AND "
            f"cv5_n320_dauc_vs_ot={cv_dauc:.5f} <= 0.000"
        )

    passed = len(stop_reasons) == 0
    verified_hashes: dict[str, str] = {
        "screen_summary_sha256": sha256_file(screen_summary_path),
        "screen_items_sha256": sha256_file(screen_items_jsonl),
        "screen_answers_sha256": sha256_file(screen_answers_jsonl),
        "screen_states_sha256": sha256_file(screen_states_bin),
        "screen_timings_sha256": sha256_file(screen_timings_path),
        "groups_check_sha256": sha256_file(groups_check_json),
    }
    if learning_curve_json is not None:
        verified_hashes["learning_curve_sha256"] = sha256_file(learning_curve_json)

    return {
        "record_type": "g1_v6_5_stage1_futility_gate",
        "futility_only": True,
        "screen_and_practice_excluded_from_stage2": True,
        "summary_rebuilt_and_verified": bool(rebuilt is not None and rebuilt == screen_summary),
        "pass": passed,
        "result": "proceed_to_stage2" if passed else "stop_futility",
        "groups_check_passed": bool(g_pass_file and src.get("groups_check_passed") is True),
        "price": price,
        "empirical_p_wrong": p_wrong,
        "empirical_p_invalid": p_invalid,
        "empirical_oracle_grid_headroom_above_ot": oracle_headroom,
        "cv5_n320_grid_lead_vs_ot": cv_grid,
        "cv5_n320_dauc_vs_ot": cv_dauc,
        "verified_hashes": verified_hashes,
        "stop_reasons": stop_reasons,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="G1 v6.5 Stage 0 and Stage 1 gates")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p0 = sub.add_parser("stage0", help="Run Stage 0 parity + bound clean price gate")
    p0.add_argument("--parity-report", type=pathlib.Path, required=True)
    p0.add_argument("--cand-jsonl", type=pathlib.Path, required=True)
    p0.add_argument("--ref-jsonl", type=pathlib.Path, required=True)
    p0.add_argument("--group1-jsonl", type=pathlib.Path, required=True)
    p0.add_argument("--clean-timings", type=pathlib.Path, required=True)
    p0.add_argument("--clean-timing-answers-jsonl", type=pathlib.Path, required=True)
    p0.add_argument("--out", type=pathlib.Path, default=None)

    p1 = sub.add_parser("stage1", help="Run Stage 1 fail-closed 400-screen exactness + futility gate")
    p1.add_argument("--screen-summary", type=pathlib.Path, required=True)
    p1.add_argument("--screen-items-jsonl", type=pathlib.Path, required=True)
    p1.add_argument("--screen-answers-jsonl", type=pathlib.Path, required=True)
    p1.add_argument("--screen-states-bin", type=pathlib.Path, required=True)
    p1.add_argument("--screen-timings", type=pathlib.Path, required=True)
    p1.add_argument("--groups-check-json", type=pathlib.Path, required=True)
    p1.add_argument("--learning-curve-json", type=pathlib.Path, default=None)
    p1.add_argument("--out", type=pathlib.Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "stage0":
        out = check_stage0_gate(
            args.parity_report, args.cand_jsonl, args.ref_jsonl, args.group1_jsonl,
            args.clean_timings, args.clean_timing_answers_jsonl,
        )
    else:
        out = check_stage1_futility_gate(
            args.screen_summary, args.screen_items_jsonl, args.screen_answers_jsonl,
            args.screen_states_bin, args.screen_timings, args.groups_check_json,
            learning_curve_json=args.learning_curve_json,
        )

    txt = json.dumps(out, indent=2, ensure_ascii=True) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(txt, encoding="utf-8")
    else:
        sys.stdout.write(txt)
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
