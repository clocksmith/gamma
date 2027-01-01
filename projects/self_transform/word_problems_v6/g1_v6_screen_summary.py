#!/usr/bin/env python3
"""G1 v6.5 Stage 1 400-Question Screen Summary Builder.

Computes aggregate-only Stage 1 summary directly from the Stage 1 out-of-fold 5-fold CV
scores (produced by the frozen score.py::Fit procedure over sealed screen-folds.json)
and cryptographically binds the summary to the exact SHA-256 digests of:
  - screen_items_jsonl   (per-item CV scores, valid, wrong; stays private to the host)
  - screen_answers_jsonl (raw Jupiter pkg16 answers JSONL for the 400)
  - screen_states_bin    (raw float32 states binary for the 400)
  - screen_timings_json  (raw clean timings JSON for the 400)
  - groups_check_json    (carried-over groups.py check report for S vs R + CPU sample/diff parity)

Fail-closed requirements on groups_check_json (real pkg16/groups.py check output):
  - 'S' dict with 'answers.jsonl' (64-char hex) MUST be present and MUST match sha256(screen_answers_jsonl).
  - 'answers_differ' (list of moved question IDs) MUST be present; len > MAX_STAGE1_MOVED_ANSWERS (4) fails groups_check_passed.
  - 'parity' dict with 'questions' (non-bool int >= 0) MUST be present; > MAX_STAGE1_CUT_QUESTIONS (22) fails groups_check_passed.
  - 'result' MUST equal 'pass' for groups_check_passed to be True.

Emits aggregate counts and metrics ONLY (zero item IDs, keys, marks, or per-item scores),
safe to pass to g1_v6_gate_and_price.py stage1 (which independently rebuilds and cross-checks
every field) and to report to the plan's author and the independent reviewer.

Dependencies: Python 3 stdlib only. Pure ASCII.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_eval_stage2 as ev

MAX_STAGE1_MOVED_ANSWERS = 4     # groups.py ANSWERS = 4 (hard cap before CPU ref)
MAX_STAGE1_CUT_QUESTIONS = 22    # 16 hash sample + 2 length endpoints + <= 4 moved answers
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_nonneg_int(val: Any, label: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"Missing or invalid non-negative integer {label}: {val!r}")
    return val


def oracle_grid_precision(n_wrong: int, n_total: int) -> float:
    """Exact oracle review-budget precision averaged across QGRID (placing all n_wrong first)."""
    vals = []
    for q in ev.QGRID:
        kq = max(1, int(q * float(n_total)))
        vals.append(float(min(n_wrong, kq)) / float(kq))
    return math.fsum(vals) / float(len(ev.QGRID))


def build_screen_summary(
    screen_items_jsonl: pathlib.Path,
    screen_answers_jsonl: pathlib.Path,
    screen_states_bin: pathlib.Path,
    screen_timings_json: pathlib.Path,
    groups_check_json: pathlib.Path,
    learning_curve_json: pathlib.Path | None = None,
) -> dict[str, Any]:
    items = [json.loads(l) for l in screen_items_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
    answers = [json.loads(l) for l in screen_answers_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
    gchk = json.loads(groups_check_json.read_text(encoding="utf-8"))

    n = len(items)
    if n == 0:
        raise ValueError("Empty screen_items_jsonl")
    if len(answers) != n:
        raise ValueError(f"Row count mismatch: screen_items={n} vs screen_answers={len(answers)}")

    item_ids = [r["id"] for r in items]
    ans_ids = [r["id"] for r in answers]
    if len(set(item_ids)) != n:
        raise ValueError("Duplicate IDs in screen_items_jsonl")
    if item_ids != ans_ids:
        raise ValueError("ID/order mismatch between screen_items_jsonl and screen_answers_jsonl")

    flat: list[dict[str, Any]] = []
    n_wrong = 0
    n_invalid = 0
    groups: set[str] = set()
    for idx, r in enumerate(items):
        v = bool(r["valid"])
        w = True if not v else bool(r["wrong"])
        if not v:
            n_invalid += 1
        if w:
            n_wrong += 1
        groups.add(str(r["group"]))
        sc = r["cv5_oof_scores"]
        for k in ("O+T+H", "O+T"):
            if k not in sc:
                raise ValueError(f"Missing cv5_oof_scores[{k!r}] at index {idx}")
            val = float(sc[k]) if v else 0.0
            if v and not math.isfinite(val):
                raise ValueError(f"Non-finite cv5_oof_scores[{k!r}] at index {idx}")
        flat.append({
            "valid": v,
            "wrong": w,
            "O+T+H": float(sc["O+T+H"]) if v else 0.0,
            "O+T": float(sc["O+T"]) if v else 0.0,
        })

    ones = [1] * n
    grid_h, r25_h, auc_h = ev.eval_arm_exact(flat, "O+T+H", ones, n)
    grid_ot, r25_ot, auc_ot = ev.eval_arm_exact(flat, "O+T", ones, n)
    oracle_grid = oracle_grid_precision(n_wrong, n)
    oracle_headroom = oracle_grid - grid_ot

    # Fail-closed: ALL real groups.py check fields (S['answers.jsonl'], answers_differ, parity['questions'], result) REQUIRED
    answers_sha = sha256_file(screen_answers_jsonl)
    s_files = gchk.get("S")
    if not isinstance(s_files, dict):
        raise ValueError(f"groups_check_json missing required 'S' dict: {s_files!r}")
    g_ans_sha = s_files.get("answers.jsonl")
    if not isinstance(g_ans_sha, str) or not HEX64_RE.match(g_ans_sha):
        raise ValueError(f"groups_check_json missing valid 64-char S['answers.jsonl']: {g_ans_sha!r}")
    if g_ans_sha != answers_sha:
        raise ValueError(f"groups_check S['answers.jsonl'] sha256 mismatch: {g_ans_sha} != {answers_sha}")

    ans_diff = gchk.get("answers_differ")
    if not isinstance(ans_diff, list):
        raise ValueError(f"groups_check_json missing valid list 'answers_differ': {ans_diff!r}")
    n_moved = len(ans_diff)

    parity_obj = gchk.get("parity")
    if not isinstance(parity_obj, dict):
        raise ValueError(f"groups_check_json missing required 'parity' dict: {parity_obj!r}")
    n_cut = _require_nonneg_int(parity_obj.get("questions"), "groups_check.parity.questions")

    groups_pass = gchk.get("result") == "pass"
    if n_moved > MAX_STAGE1_MOVED_ANSWERS:
        groups_pass = False
    if n_cut > MAX_STAGE1_CUT_QUESTIONS:
        groups_pass = False

    bound_hashes: dict[str, str] = {
        "screen_items_sha256": sha256_file(screen_items_jsonl),
        "screen_answers_sha256": answers_sha,
        "screen_states_sha256": sha256_file(screen_states_bin),
        "screen_timings_sha256": sha256_file(screen_timings_json),
        "groups_check_sha256": sha256_file(groups_check_json),
    }

    lc_diag: dict[str, Any] | None = None
    if learning_curve_json is not None:
        lc_diag = json.loads(learning_curve_json.read_text(encoding="utf-8"))
        bound_hashes["learning_curve_sha256"] = sha256_file(learning_curve_json)

    return {
        "schema_version": "1.0",
        "record_type": "g1_v6_5_stage1_screen_summary",
        "aggregate_only": True,
        "n_screen": int(n),
        "n_groups": int(len(groups)),
        "n_wrong": int(n_wrong),
        "n_invalid": int(n_invalid),
        "empirical_p_wrong": round(float(n_wrong) / float(n), 6),
        "empirical_p_invalid": round(float(n_invalid) / float(n), 6),
        "oracle_grid_precision": round(oracle_grid, 6),
        "cv5_n320_ot_grid_precision": round(grid_ot, 6),
        "cv5_n320_oth_grid_precision": round(grid_h, 6),
        "empirical_oracle_grid_headroom_above_ot": round(oracle_headroom, 6),
        "cv5_n320_grid_lead_vs_ot": round(grid_h - grid_ot, 6),
        "cv5_n320_lead25_vs_ot": round(r25_h - r25_ot, 6),
        "cv5_n320_dauc_vs_ot": round(auc_h - auc_ot, 6),
        "groups_check_n_moved": int(n_moved),
        "groups_check_n_cut_questions": int(n_cut),
        "groups_check_passed": bool(groups_pass),
        "learning_curve_and_spectrum_diagnostic": lc_diag,
        "bound_hashes": bound_hashes,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build cryptographically bound G1 v6.5 Stage 1 400-screen summary")
    ap.add_argument("--screen-items-jsonl", type=pathlib.Path, required=True)
    ap.add_argument("--screen-answers-jsonl", type=pathlib.Path, required=True)
    ap.add_argument("--screen-states-bin", type=pathlib.Path, required=True)
    ap.add_argument("--screen-timings-json", type=pathlib.Path, required=True)
    ap.add_argument("--groups-check-json", type=pathlib.Path, required=True)
    ap.add_argument("--learning-curve-json", type=pathlib.Path, default=None)
    ap.add_argument("--out", type=pathlib.Path, default=None)
    args = ap.parse_args(argv)

    summary = build_screen_summary(
        args.screen_items_jsonl,
        args.screen_answers_jsonl,
        args.screen_states_bin,
        args.screen_timings_json,
        args.groups_check_json,
        args.learning_curve_json,
    )
    txt = json.dumps(summary, indent=2, ensure_ascii=True) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(txt, encoding="utf-8")
    else:
        sys.stdout.write(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
