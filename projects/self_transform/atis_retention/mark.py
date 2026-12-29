#!/usr/bin/env python3
"""Mark locked Inkling answers for the ATIS lesson-retention pilot (G3).

Strictly read-only; verifies fixed opening, dataset/panel invariants, receipt settings, and
questions/key/receipt/answers SHA-256 locks before running any SQL.
Prints aggregate totals and verdict ONLY (never prints questions, SQL, answers, or IDs).
Uses explicit `require()` checks raising ValueError (never `assert`, safe under `python -O`).

Usage:
    python3 -B mark.py OUT_DIR RUN_DIR ATIS_SQLITE --fixed-opening N [--questions-sha256 HEX] [--key-sha256 HEX] [--receipt-sha256 HEX] [--answers-sha256 HEX]
    python3 -B mark.py OUT_DIR RUN_DIR ATIS_SQLITE --fixed-opening N --previous-out OUT_12 --previous-run RUN_12 [...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import retention as ret

EXPECTED_SETTINGS = {
    "arm": "once",
    "level": "0.2",
    "opened": True,
    "thought_cap": 0,
    "window": 5120,
    "answer_cap": 1280,
    "lanes": 12,
}
EXPECTED_DEV_CLEAN = 280
EXPECTED_D_FULL = 33
EXPECTED_DROPPED = 39
EXPECTED_FULL_BANK = 4347
ALL33_NET_BAR = 14
FENCE_RE = re.compile(r"^\s*```(?:sql|sqlite)?\s*\n(.*?)\n?```\s*$", re.IGNORECASE | re.DOTALL)


def require(cond: bool, msg: str) -> None:
    """Fail-closed check that cannot be stripped by `python -O`."""
    if not cond:
        raise ValueError(msg)


def digest_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_sql(raw_answer: str) -> tuple[str, bool]:
    """Extract SQL from Inkling's reply, stripping whitespace and at most one SQL fence."""
    s = raw_answer.strip()
    m = FENCE_RE.match(s)
    fenced = False
    if m is not None:
        s = m.group(1).strip()
        fenced = True
    if s.endswith(";"):
        s = s[:-1].strip()
    return s, fenced


def _load_and_score_one(
    out_dir: Path,
    run_dir: Path,
    run_sql: Any,
    *,
    expected_fixed_opening: int | None = None,
    expected_questions_sha256: str | None = None,
    expected_key_sha256: str | None = None,
    expected_receipt_sha256: str | None = None,
    expected_answers_sha256: str | None = None,
    verify_panel_counts: bool = True,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """Verify hashes, fixed opening, panel counts & receipt for one run, execute SQL, return summary."""
    key_p = out_dir / "key.json"
    q_p = out_dir / "questions.jsonl"
    rec_p = run_dir / "receipt.json"
    ans_p = run_dir / "answers.jsonl"
    for p in (key_p, q_p, rec_p, ans_p):
        require(p.is_file(), f"missing required file: {p}")

    q_sha = digest_file(q_p)
    key_sha = digest_file(key_p)
    rec_sha = digest_file(rec_p)
    ans_sha = digest_file(ans_p)

    if expected_questions_sha256 is not None:
        require(q_sha == expected_questions_sha256, f"questions.jsonl SHA-256 mismatch: {q_sha}")
    if expected_key_sha256 is not None:
        require(key_sha == expected_key_sha256, f"key.json SHA-256 mismatch: {key_sha}")
    if expected_receipt_sha256 is not None:
        require(rec_sha == expected_receipt_sha256, f"receipt.json SHA-256 mismatch: {rec_sha}")
    if expected_answers_sha256 is not None:
        require(ans_sha == expected_answers_sha256, f"answers.jsonl SHA-256 mismatch: {ans_sha}")

    key = json.loads(key_p.read_text(encoding="utf-8"))
    receipt = json.loads(rec_p.read_text(encoding="utf-8"))

    require(key["questions_sha256"] == q_sha, "questions.jsonl does not match key.json")
    require(receipt.get("data") == q_sha, "receipt data SHA-256 does not match questions.jsonl")
    require(receipt.get("answers") == ans_sha, "receipt answers SHA-256 does not match answers.jsonl")

    for k, want in EXPECTED_SETTINGS.items():
        require(receipt.get(k) == want, f"receipt setting mismatch for {k}: {receipt.get(k)!r} != {want!r}")

    fixed_opening = receipt.get("fixed_opening")
    require(isinstance(fixed_opening, int) and fixed_opening > 0, f"missing/invalid fixed_opening in receipt: {fixed_opening!r}")
    require(receipt.get("read_once") == fixed_opening, f"read_once {receipt.get('read_once')!r} != fixed_opening {fixed_opening}")
    if expected_fixed_opening is not None:
        require(fixed_opening == expected_fixed_opening, f"fixed_opening {fixed_opening} != expected {expected_fixed_opening}")

    mix_sha = key.get("mix_seed_sha256")
    require(isinstance(mix_sha, str) and len(mix_sha) == 64, "missing/invalid mix_seed_sha256 in key.json")

    if verify_panel_counts:
        require(key.get("dev_clean") == EXPECTED_DEV_CLEAN, f"dev_clean {key.get('dev_clean')} != {EXPECTED_DEV_CLEAN}")
        require(key.get("D_full") == EXPECTED_D_FULL, f"D_full {key.get('D_full')} != {EXPECTED_D_FULL}")
        require(key.get("examples_dropped") == EXPECTED_DROPPED, f"examples_dropped {key.get('examples_dropped')} != {EXPECTED_DROPPED}")
        require(key.get("full_bank_size") == EXPECTED_FULL_BANK, f"full_bank_size {key.get('full_bank_size')} != {EXPECTED_FULL_BANK}")
        mode = key.get("mode")
        want_pairs = {"pilot12": 12, "rest21": 21, "all33": 33}.get(mode)
        require(want_pairs is not None and key.get("n_pairs") == want_pairs, f"unexpected mode/n_pairs: {mode}/{key.get('n_pairs')}")

    ans_rows = [json.loads(line) for line in ans_p.read_text(encoding="utf-8").splitlines() if line.strip()]
    records = key["records"]
    require(len(ans_rows) == len(records), f"answer count {len(ans_rows)} != key count {len(records)}")
    by_id = {r["id"]: r for r in ans_rows}
    require(len(by_id) == len(records) and set(by_id.keys()) == set(records.keys()), "answer IDs do not match key.json")
    require(not any(r.get("think", {}).get("started") for r in ans_rows), "thought started in once arm")
    require(all(r.get("shared_tokens") == fixed_opening for r in ans_rows), "answer shared_tokens != fixed_opening")

    pairs: dict[int, dict[str, dict[str, Any]]] = {}
    arm_diag: dict[str, dict[str, int]] = {
        arm: {
            "total": 0,
            "right": 0,
            "wrong_rows": 0,
            "truncated": 0,
            "empty_answer": 0,
            "not_a_read": 0,
            "sql_error": 0,
            "capped": 0,
            "fenced": 0,
            "answer_tokens_sum": 0,
        }
        for arm in ("baseline", "retained")
    }

    for rid, meta in records.items():
        row = by_id[rid]
        arm = str(meta["arm"])
        require(arm in arm_diag, f"unexpected arm: {arm}")
        d = arm_diag[arm]
        d["total"] += 1
        d["answer_tokens_sum"] += int(row.get("answer_tokens", 0))

        # Reference SQL always fails closed
        ref = run_sql(str(meta["ref_sql0"]))
        require(type(ref) is frozenset and bool(ref), "reference SQL failed or returned empty rows")

        is_right = False
        if not bool(row.get("ended")):
            d["truncated"] += 1
        else:
            sql_text, fenced = extract_sql(str(row.get("answer", "")))
            if fenced:
                d["fenced"] += 1
            if not sql_text:
                d["empty_answer"] += 1
            elif "\x00" in sql_text:
                d["sql_error"] += 1
            else:
                try:
                    pred = run_sql(sql_text)
                except RuntimeError:
                    d["not_a_read"] += 1
                except (sqlite3.Error, sqlite3.Warning, ValueError):
                    d["sql_error"] += 1
                else:
                    if pred == "cap":
                        d["capped"] += 1
                    elif pred == "error" or type(pred) is not frozenset:
                        d["sql_error"] += 1
                    elif pred == ref:
                        d["right"] += 1
                        is_right = True
                    else:
                        d["wrong_rows"] += 1

        cidx = int(meta["clean_index"])
        pairs.setdefault(cidx, {})[arm] = {"right": is_right}

    pair_list: list[dict[str, Any]] = []
    for cidx in sorted(pairs.keys()):
        pm = pairs[cidx]
        require(set(pm.keys()) == {"baseline", "retained"}, f"incomplete pair at clean_index {cidx}")
        pair_list.append({
            "clean_index": cidx,
            "baseline_right": bool(pm["baseline"]["right"]),
            "retained_right": bool(pm["retained"]["right"]),
        })

    meta_out = {
        "mode": key["mode"],
        "draw_seed": key["draw_seed"],
        "mix_seed_sha256": mix_sha,
        "fixed_opening": fixed_opening,
        "dev_clean": key["dev_clean"],
        "D_full": key["D_full"],
        "examples_dropped": key["examples_dropped"],
        "full_bank_size": key["full_bank_size"],
        "n_pairs": len(pair_list),
        "digests": {
            "questions_sha256": q_sha,
            "key_sha256": key_sha,
            "receipt_sha256": rec_sha,
            "answers_sha256": ans_sha,
        },
        "arm_diagnostics": arm_diag,
        "cost": {
            "fixed_opening": fixed_opening,
            "warm_read_once": receipt.get("warm_read_once"),
            "read_once": receipt.get("read_once"),
            "read_alone": receipt.get("read_alone"),
            "steps": receipt.get("steps"),
            "cpu_seconds": receipt.get("cpu_seconds"),
            "peak_bytes": receipt.get("peak_bytes"),
        },
    }
    return meta_out, pair_list, receipt


def score_pairs(pairs: list[dict[str, Any]]) -> dict[str, int]:
    both_right = sum(1 for p in pairs if p["baseline_right"] and p["retained_right"])
    both_wrong = sum(1 for p in pairs if (not p["baseline_right"]) and (not p["retained_right"]))
    ret_only = sum(1 for p in pairs if p["retained_right"] and (not p["baseline_right"]))
    base_only = sum(1 for p in pairs if p["baseline_right"] and (not p["retained_right"]))
    return {
        "n_pairs": len(pairs),
        "baseline_right": both_right + base_only,
        "retained_right": both_right + ret_only,
        "both_right": both_right,
        "both_wrong": both_wrong,
        "retained_only_right": ret_only,
        "baseline_only_right": base_only,
        "net": ret_only - base_only,
    }


def mark_runs(
    out_dir: Path,
    run_dir: Path,
    db_path: Path,
    *,
    expected_fixed_opening: int | None = None,
    expected_questions_sha256: str | None = None,
    expected_key_sha256: str | None = None,
    expected_receipt_sha256: str | None = None,
    expected_answers_sha256: str | None = None,
    previous_out_dir: Path | None = None,
    previous_run_dir: Path | None = None,
    previous_questions_sha256: str | None = None,
    previous_key_sha256: str | None = None,
    previous_receipt_sha256: str | None = None,
    previous_answers_sha256: str | None = None,
    verify_sha256: bool = True,
    rival_path: Path | None = None,
) -> dict[str, Any]:
    """Mark one run (pilot12 or all33) or combine pilot12 + rest21 into all 33 pairs."""
    require(db_path.is_file(), f"missing SQLite DB: {db_path}")
    rival_mod, rival_sha = ret.load_rival_module(rival_path)
    db_sha = digest_file(db_path)
    if verify_sha256:
        require(db_sha == ret.EXPECTED_SQLITE_SHA256, f"atis.sqlite SHA-256 mismatch: {db_sha}")
        require(rival_sha == ret.EXPECTED_RIVAL_SHA256, f"rival.py SHA-256 mismatch: {rival_sha}")
    run_sql = rival_mod.engine(db_path)

    cur_meta, cur_pairs, cur_rec = _load_and_score_one(
        out_dir,
        run_dir,
        run_sql,
        expected_fixed_opening=expected_fixed_opening,
        expected_questions_sha256=expected_questions_sha256,
        expected_key_sha256=expected_key_sha256,
        expected_receipt_sha256=expected_receipt_sha256,
        expected_answers_sha256=expected_answers_sha256,
        verify_panel_counts=verify_sha256,
    )

    if previous_out_dir is not None or previous_run_dir is not None:
        require(previous_out_dir is not None and previous_run_dir is not None, "pass both --previous-out and --previous-run")
        prev_meta, prev_pairs, prev_rec = _load_and_score_one(
            previous_out_dir,
            previous_run_dir,
            run_sql,
            expected_fixed_opening=expected_fixed_opening,
            expected_questions_sha256=previous_questions_sha256,
            expected_key_sha256=previous_key_sha256,
            expected_receipt_sha256=previous_receipt_sha256,
            expected_answers_sha256=previous_answers_sha256,
            verify_panel_counts=verify_sha256,
        )
        require(prev_meta["mode"] == "pilot12" and cur_meta["mode"] == "rest21", "combined marking requires pilot12 + rest21")
        require(prev_meta["draw_seed"] == cur_meta["draw_seed"], "pilot12 and rest21 draw seeds must match")
        require(prev_meta["fixed_opening"] == cur_meta["fixed_opening"], "pilot12 and rest21 fixed_opening must match")
        # Require identical batch/model settings in both stages
        for k in ("arm", "level", "opened", "thought_cap", "window", "answer_cap", "lanes", "model", "tokenizer", "threads"):
            require(prev_rec.get(k) == cur_rec.get(k), f"stage setting mismatch on {k}: {prev_rec.get(k)!r} != {cur_rec.get(k)!r}")
        prev_ids = {p["clean_index"] for p in prev_pairs}
        cur_ids = {p["clean_index"] for p in cur_pairs}
        require(prev_ids.isdisjoint(cur_ids), "pilot12 and rest21 overlap")
        all_pairs = prev_pairs + cur_pairs
        if verify_sha256:
            require(len(all_pairs) == EXPECTED_D_FULL, f"combined pairs {len(all_pairs)} != {EXPECTED_D_FULL}")
        summary = score_pairs(all_pairs)
        verdict = "PASS_ALL33_NET_GE_14" if summary["net"] >= ALL33_NET_BAR else "STOP_ALL33_NET_LT_14"
        return {
            "verdict": verdict,
            "mode": "combined_all33",
            "combined_scores": summary,
            "pilot12_run": prev_meta,
            "rest21_run": cur_meta,
            "net_bar": ALL33_NET_BAR,
        }

    summary = score_pairs(cur_pairs)
    mode = cur_meta["mode"]
    if mode == "pilot12":
        verdict = "EARNS_REST21_ONLY" if summary["net"] >= 1 else "STOP_PILOT12_NET_LE_0"
        bar = 1
    elif mode == "all33":
        verdict = "PASS_ALL33_NET_GE_14" if summary["net"] >= ALL33_NET_BAR else "STOP_ALL33_NET_LT_14"
        bar = ALL33_NET_BAR
    else:
        verdict = "REST21_ONLY_COMBINE_WITH_PILOT12"
        bar = ALL33_NET_BAR

    return {
        "verdict": verdict,
        "mode": mode,
        "scores": summary,
        "run": cur_meta,
        "net_bar": bar,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path, help="Private OUT_DIR created by make_prompts.py")
    parser.add_argument("run_dir", type=Path, help="Runner output directory containing receipt.json and answers.jsonl")
    parser.add_argument("atis_sqlite", type=Path, help="Path to atis.sqlite (read-only)")
    parser.add_argument("--fixed-opening", type=int, required=True, help="Expected fixed token opening length from preflight")
    parser.add_argument("--questions-sha256", type=str, default=None)
    parser.add_argument("--key-sha256", type=str, default=None)
    parser.add_argument("--receipt-sha256", type=str, default=None)
    parser.add_argument("--answers-sha256", type=str, default=None)
    parser.add_argument("--previous-out", type=Path, default=None)
    parser.add_argument("--previous-run", type=Path, default=None)
    parser.add_argument("--previous-questions-sha256", type=str, default=None)
    parser.add_argument("--previous-key-sha256", type=str, default=None)
    parser.add_argument("--previous-receipt-sha256", type=str, default=None)
    parser.add_argument("--previous-answers-sha256", type=str, default=None)
    parser.add_argument("--allow-synthetic", action="store_true")
    args = parser.parse_args(argv)

    rep = mark_runs(
        args.out_dir,
        args.run_dir,
        args.atis_sqlite,
        expected_fixed_opening=args.fixed_opening,
        expected_questions_sha256=args.questions_sha256,
        expected_key_sha256=args.key_sha256,
        expected_receipt_sha256=args.receipt_sha256,
        expected_answers_sha256=args.answers_sha256,
        previous_out_dir=args.previous_out,
        previous_run_dir=args.previous_run,
        previous_questions_sha256=args.previous_questions_sha256,
        previous_key_sha256=args.previous_key_sha256,
        previous_receipt_sha256=args.previous_receipt_sha256,
        previous_answers_sha256=args.previous_answers_sha256,
        verify_sha256=not args.allow_synthetic,
    )
    print(json.dumps(rep, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
