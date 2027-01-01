#!/usr/bin/env python3
"""G1 v6.5 Stage 2 Evaluator: Pre-Registered Estimand A (Primary) + Estimand B (Secondary Only).

Implements the exact frozen Stage 2 decision rule for G1 v6.5:
  - CLI parameters MARGIN, BOOT, and SEED are HARD-LOCKED (no CLI override flags exist):
      PRODUCTION_MARGIN = 0.020
      PRODUCTION_BOOT_B = 4000
      PRODUCTION_SEED   = 20270101
  - Blind-first sealed-record cryptographic binding ONLY (no pre-marked mode):
      Production CLI 'judge' REFUSES unless ALL checks pass BEFORE touching keys-judge-{1250|1400}.jsonl:
        * seal_json['record'] == 'g1_v6_split_seal'
        * keys_judge_jsonl.resolve().parent == seal_json.resolve().parent
        * sha256(seal_json) == sealed_record['seal_json_sha256'] == binding['seal_json_sha256']
        * selected_stage2_n_half in (1250, 1400) matches sealed_record and binding
        * sha256(scores_jsonl) == binding['scores_sha256']
        * binding['weights_sha256'] == sealed_record['weights_sha256']
        * binding['judge_answers_sha256'] == sealed_record['judge_answers_sha256']
        * binding['judge_states_sha256'] == sealed_record['judge_states_sha256']
        * keys_judge_jsonl.name == f'keys-judge-{selected_stage2_n_half}.jsonl'
        * sha256(keys_judge_jsonl) == sealed_record['keys_judge_sha256'] == seal_json['files'][keys_judge_jsonl.name]
        * binding['states_joined'] is True and sealed_record['states_joined'] is True
  - Fixed write-once 'opened-judge' marker (NO CLI path option):
      Fixed path is seal_json.resolve().parent / 'opened-judge' (no mkdir; seal folder must
      already exist). Created exclusively via open(..., 'xb') writing 'marks opened once\\n'
      AFTER all hash/seal checks pass and BEFORE reading keys-judge-{1250|1400}.jsonl. Any
      second attempt fails loudly with FileExistsError; any failed check stops BEFORE burning it.
  - Exact Decimal(r['key']) matching 75a72ac2c run.py.
  - Four distinct frozen verdict IDs and literal wordings:
      1. 'pass'                          : all 4 rival 1-sided 95% lower bounds > +0.020
      2. 'no_useful_gain_upper_bound'    : judged on N_judge, O+T 1-sided 95% upper bound < +0.020
      3. 'no_useful_gain_no_state_joined': early stop on N_fit inner CV before judging N_judge
      4. 'open'                          : inconclusive on N_judge (carries 4-rival power context
                                           in both frozen wording and required structured field)
  - Primary estimand (DECIDING): Estimand A = mean lead over fixed review-budget grid
    q in {0.10, 0.15, 0.20, 0.25, 0.30, 0.40}, margin = +0.020, whole-group percentile
    bootstrap (B = 4,000) against ALL FOUR pre-registered rivals simultaneously:
      ('O+T', 'O', 'O+T, no extras', 'raw_log_probability')
  - Secondary estimand (DESCRIPTIVE ONLY -- NEVER DECIDING, NEVER PROMOTED AFTER UNBLINDING):
    Estimand B = paired tie-safe Mann-Whitney dAUC and top-25% lead (lead25).

Dependencies: Python 3 stdlib only. Pure ASCII.
"""

from __future__ import annotations

import argparse
from decimal import Decimal
import hashlib
import json
import math
import pathlib
import random
import re
import sys
from typing import Any

QGRID: tuple[float, ...] = (0.10, 0.15, 0.20, 0.25, 0.30, 0.40)
PRODUCTION_MARGIN = 0.020
PRODUCTION_BOOT_B = 4000
PRODUCTION_SEED = 20270101
VALID_STAGE2_N_HALF: tuple[int, ...] = (1250, 1400)
OPENED_MARKER_NAME = "opened-judge"
RIVAL_KEYS: tuple[str, ...] = ("O+T", "O", "O+T, no extras", "raw_log_probability")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

# Required structured 4-rival power context (from g1_power_4rival_check.jsonl at N_judge=1,250, goal=+0.04)
FOUR_RIVAL_POWER_CONTEXT_N1250_GOAL004: dict[str, Any] = {
    "source": "g1_power_4rival_check.jsonl",
    "n_judge": 1250,
    "goal_fitted_lead25_ot": 0.04,
    "estimand_scope": "already_fitted_scorer_on_n_judge_conditional_on_n_fit_shrinkage",
    "hierarchy_all4_pct": {"own_noise_0_1": [62.3, 82.55], "own_noise_0_4": [40.0, 43.8]},
    "tied_rivals_all4_pct": {"own_noise_0_1": [12.95, 15.25], "own_noise_0_4": [9.05, 11.2]},
}

FROZEN_VERDICT_WORDINGS: dict[str, str] = {
    "pass": (
        "PASS (public GSM8K development evidence only): On N_judge fresh GSM8K answers, "
        "O+T+H beat all four pre-registered rivals (O+T, O, O+T no extras, and raw_log_probability) "
        "simultaneously by more than +0.020 extra wrong answers per review (+1.0 per 50 reviews) "
        "averaged over the fixed review-budget grid q in {10%, 15%, 20%, 25%, 30%, 40%} "
        "(1-sided 95% whole-group percentile bootstrap lower bound, B=4,000). Because GSM8K "
        "has been public since 2021, this does not establish G1 by itself; it earns a frozen-fit "
        "test on fresh private questions."
    ),
    "no_useful_gain_upper_bound": (
        "NO USEFUL GAIN (judged upper bound below bar): On N_judge fresh GSM8K answers, "
        "the 1-sided 95% whole-group percentile bootstrap upper bound (B=4,000) for O+T+H "
        "minus full O+T over the fixed review-budget grid q in {10%, 15%, 20%, 25%, 30%, 40%} "
        "fell below +0.020. This path stops without adding questions and without promoting "
        "secondary Estimand B."
    ),
    "no_useful_gain_no_state_joined": (
        "NO USEFUL GAIN (early stop -- no state block joined on N_fit inner CV): Inside the "
        "frozen score.py::Fit 4-fold whole-group inner CV on N_fit, no hidden-state block "
        "h0..h{L-1} improved MSE over full O+T, so O+T+H is identical to O+T. Stage 2 stops "
        "before reading or opening N_judge (the judge reading never runs), without adding questions and "
        "without promoting secondary Estimand B."
    ),
    "open": (
        "OPEN (inconclusive): On N_judge fresh GSM8K answers, the whole-group percentile "
        "bootstrap bounds (B=4,000) over the fixed review-budget grid q in {10%, 15%, 20%, 25%, "
        "30%, 40%} neither cleared +0.020 against all four pre-registered rivals simultaneously "
        "nor ruled out +0.020 against full O+T. Context on 4-rival statistical power at "
        "N_judge=1,250 and true fitted lead +0.04 (g1_power_4rival_check.jsonl): hierarchy "
        "62.3-82.6% (own_noise=0.1) and 40.0-43.8% (own_noise=0.4); tied rivals 13.0-15.3% "
        "(own_noise=0.1) and 9.1-11.2% (own_noise=0.4). The result remains open; no questions "
        "are added afterwards and secondary Estimand B is not promoted."
    ),
}


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_hex64(value: Any, label: str) -> str:
    if not isinstance(value, str) or not HEX64_RE.match(value):
        raise ValueError(f"Invalid or missing 64-char sha256 hex for {label}: {value!r}")
    return value


def _require_n_half(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value not in VALID_STAGE2_N_HALF:
        raise ValueError(f"Invalid or missing {label}: expected one of {VALID_STAGE2_N_HALF}, got {value!r}")
    return value


def verify_stage2_scores_and_keys_binding(
    scores_jsonl: pathlib.Path,
    keys_judge_jsonl: pathlib.Path,
    binding: dict[str, Any],
    sealed_record: dict[str, Any],
    seal_json_path: pathlib.Path,
) -> dict[str, Any]:
    """Verify full cryptographic & seal binding BEFORE opening keys-judge-{1250|1400}.jsonl."""
    seal = json.loads(seal_json_path.read_text(encoding="utf-8"))
    if seal.get("record") != "g1_v6_split_seal":
        raise ValueError(f"Invalid seal_json record type: {seal.get('record')!r}")

    # keys-judge MUST live in the exact same folder as seal-v6.json
    if keys_judge_jsonl.resolve().parent != seal_json_path.resolve().parent:
        raise ValueError(
            f"keys_judge_jsonl must reside in seal-v6.json's directory: "
            f"{keys_judge_jsonl.resolve().parent} != {seal_json_path.resolve().parent}"
        )

    actual_seal_sha = sha256_file(seal_json_path)
    seal_rec_seal_sha = _require_hex64(sealed_record.get("seal_json_sha256"), "sealed_record.seal_json_sha256")
    bind_seal_sha = _require_hex64(binding.get("seal_json_sha256"), "binding.seal_json_sha256")
    if actual_seal_sha != seal_rec_seal_sha or actual_seal_sha != bind_seal_sha:
        raise ValueError(
            f"seal_json_sha256 mismatch: actual={actual_seal_sha}, sealed_record={seal_rec_seal_sha}, binding={bind_seal_sha}"
        )

    n_half = _require_n_half(sealed_record.get("selected_stage2_n_half"), "sealed_record.selected_stage2_n_half")
    bind_n_half = _require_n_half(binding.get("selected_stage2_n_half"), "binding.selected_stage2_n_half")
    if n_half != bind_n_half:
        raise ValueError(f"selected_stage2_n_half mismatch: sealed_record={n_half} != binding={bind_n_half}")

    expected_keys_name = f"keys-judge-{n_half}.jsonl"
    if keys_judge_jsonl.name != expected_keys_name:
        raise ValueError(f"Expected judging keys file named {expected_keys_name!r}, got {keys_judge_jsonl.name!r}")

    seal_files = seal.get("files")
    if not isinstance(seal_files, dict) or expected_keys_name not in seal_files:
        raise ValueError(f"seal-v6.json missing files[{expected_keys_name!r}]")
    seal_keys_sha_from_seal = _require_hex64(seal_files[expected_keys_name], f"seal.files[{expected_keys_name}]")
    seal_rec_keys_sha = _require_hex64(sealed_record.get("keys_judge_sha256"), "sealed_record.keys_judge_sha256")
    actual_keys_sha = sha256_file(keys_judge_jsonl)
    if actual_keys_sha != seal_keys_sha_from_seal or actual_keys_sha != seal_rec_keys_sha:
        raise ValueError(
            f"keys_judge_sha256 mismatch: actual={actual_keys_sha}, seal={seal_keys_sha_from_seal}, sealed_record={seal_rec_keys_sha}"
        )

    actual_scores_sha = sha256_file(scores_jsonl)
    bind_scores_sha = _require_hex64(binding.get("scores_sha256"), "binding.scores_sha256")
    if bind_scores_sha != actual_scores_sha:
        raise ValueError(f"scores_sha256 mismatch: binding={bind_scores_sha} != actual={actual_scores_sha}")

    bind_w = _require_hex64(binding.get("weights_sha256"), "binding.weights_sha256")
    seal_w = _require_hex64(sealed_record.get("weights_sha256"), "sealed_record.weights_sha256")
    if bind_w != seal_w:
        raise ValueError(f"weights_sha256 mismatch: binding={bind_w} != sealed_record={seal_w}")

    bind_ja = _require_hex64(binding.get("judge_answers_sha256"), "binding.judge_answers_sha256")
    seal_ja = _require_hex64(sealed_record.get("judge_answers_sha256"), "sealed_record.judge_answers_sha256")
    if bind_ja != seal_ja:
        raise ValueError(f"judge_answers_sha256 mismatch: binding={bind_ja} != sealed_record={seal_ja}")

    bind_js = _require_hex64(binding.get("judge_states_sha256"), "binding.judge_states_sha256")
    seal_js = _require_hex64(sealed_record.get("judge_states_sha256"), "sealed_record.judge_states_sha256")
    if bind_js != seal_js:
        raise ValueError(f"judge_states_sha256 mismatch: binding={bind_js} != sealed_record={seal_js}")

    if binding.get("states_joined") is not True or sealed_record.get("states_joined") is not True:
        raise ValueError(
            "states_joined is not true; use early-stop verdict 'no_useful_gain_no_state_joined' instead of judging N_judge"
        )

    return {
        "selected_stage2_n_half": n_half,
        "seal_json_sha256": actual_seal_sha,
        "scores_sha256": actual_scores_sha,
        "keys_judge_sha256": actual_keys_sha,
        "weights_sha256": seal_w,
        "judge_answers_sha256": seal_ja,
        "judge_states_sha256": seal_js,
    }


def join_scores_with_keys_in_memory(
    score_rows: list[dict[str, Any]],
    key_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Mark unlabeled Stage 2 score rows against sealed keys-judge in memory using exact Decimal(r['key'])."""
    key_map: dict[str, Decimal] = {}
    for kr in key_rows:
        kid = str(kr["id"])
        if kid in key_map:
            raise ValueError(f"Duplicate ID in keys_judge_jsonl: {kid!r}")
        key_map[kid] = Decimal(kr["key"])

    score_ids = [str(sr["id"]) for sr in score_rows]
    if len(set(score_ids)) != len(score_ids):
        raise ValueError("Duplicate ID in scores_jsonl")
    if set(score_ids) != set(key_map.keys()):
        raise ValueError(
            f"ID set mismatch between scores_jsonl ({len(score_ids)}) and keys_judge_jsonl ({len(key_map)})"
        )

    out: list[dict[str, Any]] = []
    for sr in score_rows:
        sid = str(sr["id"])
        valid = bool(sr["valid"])
        val = sr.get("value")
        if not valid or val is None:
            wrong = True
            valid = False
        else:
            wrong = Decimal(val) != key_map[sid]
        out.append({
            "id": sid,
            "group": str(sr["group"]),
            "valid": valid,
            "wrong": wrong,
            "scores": sr["scores"],
        })
    return out


def make_early_stop_verdict(frozen_fit_meta: dict[str, Any]) -> dict[str, Any]:
    """Emit the distinct frozen early-stop verdict when no hidden-state block joins on N_fit inner CV."""
    if frozen_fit_meta.get("states_joined") is not False:
        raise ValueError("make_early_stop_verdict requires frozen_fit_meta['states_joined'] == false")
    weights_sha = _require_hex64(frozen_fit_meta.get("weights_sha256"), "frozen_fit_meta.weights_sha256")
    fit_ans_sha = _require_hex64(frozen_fit_meta.get("fit_answers_sha256"), "frozen_fit_meta.fit_answers_sha256")
    verdict = "no_useful_gain_no_state_joined"
    return {
        "schema_version": "1.0",
        "record_type": "g1_v6_5_stage2_aggregate_result",
        "verdict_branch": "early_stop_before_judge",
        "n_fit": int(frozen_fit_meta["n_fit"]),
        "n_judge": 0,
        "n_judge_opened": False,
        "states_joined": False,
        "locked_parameters": {
            "margin": PRODUCTION_MARGIN,
            "boot_resamples": PRODUCTION_BOOT_B,
            "boot_seed": PRODUCTION_SEED,
            "rivals": list(RIVAL_KEYS),
        },
        "verified_binding": {
            "weights_sha256": weights_sha,
            "fit_answers_sha256": fit_ans_sha,
            "judge_answers_sha256": None,
        },
        "primary_estimand": {
            "name": "Estimand A: mean lead over fixed review-budget grid q in {0.10, 0.15, 0.20, 0.25, 0.30, 0.40}",
            "grid": list(QGRID),
            "margin": PRODUCTION_MARGIN,
            "verdict": verdict,
            "frozen_verdict_wording": FROZEN_VERDICT_WORDINGS[verdict],
            "four_rival_power_context": FOUR_RIVAL_POWER_CONTEXT_N1250_GOAL004,
            "by_rival": None,
        },
        "secondary_estimand_descriptive_only": {
            "deciding": False,
            "promotion_prohibited_after_unblinding": True,
            "by_rival": None,
        },
    }


def eval_arm_exact(
    items: list[dict[str, Any]],
    score_key: str,
    weights: list[int],
    tot: int,
) -> tuple[float, float, float]:
    """Compute exact (grid_10_40, rate25, auc) on a weighted sample."""
    grouped: list[tuple[int, float, int, int]] = []
    for idx, it in enumerate(items):
        w = weights[idx]
        if w == 0:
            continue
        v = bool(it["valid"])
        y = 1 if (not v or bool(it["wrong"])) else 0
        sc = float("inf") if not v else float(it[score_key])
        if v and not math.isfinite(sc):
            raise ValueError(f"Non-finite score for valid item index {idx}, key {score_key}: {sc}")
        grouped.append((0 if not v else 1, -sc if v else 0.0, y, w))

    grouped.sort(key=lambda r: (r[0], r[1]))

    kq = [max(1, int(q * float(tot))) for q in QGRID]
    q_ptr = 0
    seen = 0
    caught_so_far = 0.0
    caught_at = [0.0] * len(QGRID)

    pos_before = 0
    n1 = 0
    n0 = 0
    conc2 = 0

    i = 0
    m = len(grouped)
    while i < m:
        g_v, g_neg_sc = grouped[i][0], grouped[i][1]
        g_pos = 0
        g_neg = 0
        while i < m and grouped[i][0] == g_v and grouped[i][1] == g_neg_sc:
            w = grouped[i][3]
            if grouped[i][2]:
                g_pos += w
            else:
                g_neg += w
            i += 1
        g_tot = g_pos + g_neg
        conc2 += 2 * pos_before * g_neg + g_pos * g_neg
        pos_before += g_pos
        n1 += g_pos
        n0 += g_neg

        prev_seen = seen
        seen += g_tot
        while q_ptr < len(QGRID) and seen >= kq[q_ptr]:
            take = kq[q_ptr] - prev_seen
            frac = (float(g_pos) / float(g_tot)) if g_tot > 0 else 0.0
            caught_at[q_ptr] = caught_so_far + float(take) * frac
            q_ptr += 1
        caught_so_far += float(g_pos)

    auc = (float(conc2) / (2.0 * float(n1) * float(n0))) if (n1 > 0 and n0 > 0) else 0.5
    grid_vals = [caught_at[j] / float(kq[j]) for j in range(len(QGRID))]
    grid_mean = math.fsum(grid_vals) / float(len(QGRID))
    rate25 = grid_vals[3]
    return grid_mean, rate25, auc


def _prebuild_arm_blocks(items: list[dict[str, Any]], score_key: str) -> list[tuple[list[int], list[int]]]:
    keyed: list[tuple[int, float, int, int]] = []
    for idx, it in enumerate(items):
        v = bool(it["valid"])
        y = 1 if (not v or bool(it["wrong"])) else 0
        sc = float("inf") if not v else float(it[score_key])
        if v and not math.isfinite(sc):
            raise ValueError(f"Non-finite score for valid item index {idx}, key {score_key}: {sc}")
        keyed.append((0 if not v else 1, -sc if v else 0.0, y, idx))
    keyed.sort(key=lambda r: (r[0], r[1], r[3]))

    blocks: list[tuple[list[int], list[int]]] = []
    i = 0
    m = len(keyed)
    while i < m:
        g_v, g_s = keyed[i][0], keyed[i][1]
        pos_idx: list[int] = []
        neg_idx: list[int] = []
        while i < m and keyed[i][0] == g_v and keyed[i][1] == g_s:
            if keyed[i][2]:
                pos_idx.append(keyed[i][3])
            else:
                neg_idx.append(keyed[i][3])
            i += 1
        blocks.append((pos_idx, neg_idx))
    return blocks


def _eval_blocks(blocks: list[tuple[list[int], list[int]]], weights: list[int], tot: int) -> tuple[float, float, float]:
    kq = [max(1, int(q * float(tot))) for q in QGRID]
    q_ptr = 0
    seen = 0
    caught_so_far = 0.0
    caught_at = [0.0] * len(QGRID)

    pos_before = 0
    n1 = 0
    n0 = 0
    conc2 = 0

    for pos_idx, neg_idx in blocks:
        g_pos = 0
        for idx in pos_idx:
            g_pos += weights[idx]
        g_neg = 0
        for idx in neg_idx:
            g_neg += weights[idx]
        g_tot = g_pos + g_neg
        if g_tot == 0:
            continue
        conc2 += 2 * pos_before * g_neg + g_pos * g_neg
        pos_before += g_pos
        n1 += g_pos
        n0 += g_neg

        if q_ptr < 6:
            prev_seen = seen
            seen += g_tot
            while q_ptr < 6 and seen >= kq[q_ptr]:
                take = kq[q_ptr] - prev_seen
                caught_at[q_ptr] = caught_so_far + float(take) * (float(g_pos) / float(g_tot))
                q_ptr += 1
            caught_so_far += float(g_pos)

    auc = (float(conc2) / (2.0 * float(n1) * float(n0))) if (n1 > 0 and n0 > 0) else 0.5
    grid_vals = [caught_at[j] / float(kq[j]) for j in range(6)]
    grid_mean = math.fsum(grid_vals) / 6.0
    rate25 = grid_vals[3]
    return grid_mean, rate25, auc


def quantile_sorted(v: list[float], q: float) -> float:
    pos = max(0.0, min(1.0, q)) * float(len(v) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - float(lo)
    return v[lo] * (1.0 - frac) + v[hi] * frac


def _evaluate_stage2_core(
    items: list[dict[str, Any]],
    *,
    n_boot: int,
    seed: int,
    margin: float,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    n = len(items)
    if n == 0:
        raise ValueError("Cannot evaluate 0 items")
    if n_boot < 100:
        raise ValueError(f"n_boot too small: {n_boot}")

    arm_keys = ("O+T+H",) + RIVAL_KEYS
    flat_items: list[dict[str, Any]] = []
    group_map: dict[str, list[int]] = {}
    n_invalid = 0
    n_wrong = 0
    for idx, raw in enumerate(items):
        grp = str(raw["group"])
        v = bool(raw["valid"])
        w = True if not v else bool(raw["wrong"])
        if not v:
            n_invalid += 1
        if w:
            n_wrong += 1
        sc = raw["scores"]
        for k in arm_keys:
            if k not in sc:
                raise ValueError(f"Missing required arm score {k!r} at item index {idx}")
        row: dict[str, Any] = {"valid": v, "wrong": w}
        for k in arm_keys:
            val = float(sc[k]) if v else 0.0
            if v and not math.isfinite(val):
                raise ValueError(f"Non-finite score for arm {k!r} at item index {idx}: {val}")
            row[k] = val
        flat_items.append(row)
        group_map.setdefault(grp, []).append(idx)

    group_lists = [group_map[g] for g in sorted(group_map.keys())]
    n_groups = len(group_lists)
    blocks = {k: _prebuild_arm_blocks(flat_items, k) for k in arm_keys}

    ones = [1] * n
    pt = {k: _eval_blocks(blocks[k], ones, n) for k in arm_keys}

    rng = random.Random(seed)
    boot_grid: dict[str, list[float]] = {r: [] for r in RIVAL_KEYS}
    boot_r25: dict[str, list[float]] = {r: [] for r in RIVAL_KEYS}
    boot_dauc: dict[str, list[float]] = {r: [] for r in RIVAL_KEYS}

    for _ in range(n_boot):
        w_vec = [0] * n
        tot = 0
        for _g in range(n_groups):
            idxs = group_lists[rng.randrange(n_groups)]
            for i in idxs:
                w_vec[i] += 1
            tot += len(idxs)
        gh, r25h, ah = _eval_blocks(blocks["O+T+H"], w_vec, tot)
        for r in RIVAL_KEYS:
            gr, r25r, ar = _eval_blocks(blocks[r], w_vec, tot)
            boot_grid[r].append(gh - gr)
            boot_r25[r].append(r25h - r25r)
            boot_dauc[r].append(ah - ar)

    primary_by_rival: dict[str, dict[str, float]] = {}
    secondary_by_rival: dict[str, dict[str, float]] = {}
    for r in RIVAL_KEYS:
        bg = sorted(boot_grid[r])
        b25 = sorted(boot_r25[r])
        ba = sorted(boot_dauc[r])
        bg_mean = math.fsum(bg) / float(n_boot)
        primary_by_rival[r] = {
            "point_grid_lead": round(pt["O+T+H"][0] - pt[r][0], 6),
            "ci95_1sided_lo": round(quantile_sorted(bg, 0.05), 6),
            "ci95_1sided_hi": round(quantile_sorted(bg, 0.95), 6),
            "boot_sd": round(
                math.sqrt(math.fsum((x - bg_mean) * (x - bg_mean) for x in bg) / float(n_boot - 1)), 6
            ),
        }
        secondary_by_rival[r] = {
            "point_dauc": round(pt["O+T+H"][2] - pt[r][2], 6),
            "dauc_ci95_1sided_lo": round(quantile_sorted(ba, 0.05), 6),
            "dauc_ci95_1sided_hi": round(quantile_sorted(ba, 0.95), 6),
            "point_lead25": round(pt["O+T+H"][1] - pt[r][1], 6),
            "lead25_ci95_1sided_lo": round(quantile_sorted(b25, 0.05), 6),
            "lead25_ci95_1sided_hi": round(quantile_sorted(b25, 0.95), 6),
        }

    all_rivals_min_lo = min(primary_by_rival[r]["ci95_1sided_lo"] for r in RIVAL_KEYS)
    ot_hi = primary_by_rival["O+T"]["ci95_1sided_hi"]
    if all_rivals_min_lo > margin:
        verdict = "pass"
    elif ot_hi < margin:
        verdict = "no_useful_gain_upper_bound"
    else:
        verdict = "open"

    return {
        "schema_version": "1.0",
        "record_type": "g1_v6_5_stage2_aggregate_result",
        "verdict_branch": "judged_on_n_judge",
        "n_judge": int(n),
        "n_judge_opened": True,
        "states_joined": True,
        "n_groups": int(n_groups),
        "n_wrong": int(n_wrong),
        "n_invalid": int(n_invalid),
        "p_wrong": round(float(n_wrong) / float(n), 6),
        "p_invalid": round(float(n_invalid) / float(n), 6),
        "locked_parameters": {
            "margin": float(margin),
            "boot_resamples": int(n_boot),
            "boot_seed": int(seed),
            "rivals": list(RIVAL_KEYS),
            "raw_log_probability_direction": "negated_answer_logp_sum (-sum_logp; higher score = higher predicted risk of being wrong)",
        },
        "verified_binding": verified_binding,
        "primary_estimand": {
            "name": "Estimand A: mean lead over fixed review-budget grid q in {0.10, 0.15, 0.20, 0.25, 0.30, 0.40}",
            "grid": list(QGRID),
            "margin": float(margin),
            "decision_rule": "pass iff all 4 rival 1-sided 95% lower bounds > margin; no_useful_gain_upper_bound iff full O+T 1-sided 95% upper bound < margin; else open (early stop before N_judge emits no_useful_gain_no_state_joined)",
            "verdict": verdict,
            "frozen_verdict_wording": FROZEN_VERDICT_WORDINGS[verdict],
            "four_rival_power_context": FOUR_RIVAL_POWER_CONTEXT_N1250_GOAL004,
            "all4_min_1sided_lo": round(all_rivals_min_lo, 6),
            "by_rival": primary_by_rival,
        },
        "secondary_estimand_descriptive_only": {
            "deciding": False,
            "promotion_prohibited_after_unblinding": True,
            "name": "Estimand B: paired dAUC and top-25% lead (descriptive only)",
            "by_rival": secondary_by_rival,
        },
    }


def evaluate_stage2_locked(
    *,
    scores_jsonl: pathlib.Path,
    keys_judge_jsonl: pathlib.Path,
    binding_json: pathlib.Path,
    sealed_record_json: pathlib.Path,
    seal_json: pathlib.Path,
    enforce_n_half_row_count: bool = True,
) -> dict[str, Any]:
    """Production locked entry point: verifies all seals/hashes, writes fixed opened-judge marker, opens keys once."""
    binding = json.loads(binding_json.read_text(encoding="utf-8"))
    sealed = json.loads(sealed_record_json.read_text(encoding="utf-8"))
    verified = verify_stage2_scores_and_keys_binding(
        scores_jsonl, keys_judge_jsonl, binding, sealed, seal_json
    )
    score_rows = [json.loads(line) for line in scores_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    if enforce_n_half_row_count and len(score_rows) != verified["selected_stage2_n_half"]:
        raise ValueError(
            f"scores_jsonl row count ({len(score_rows)}) != selected_stage2_n_half ({verified['selected_stage2_n_half']})"
        )

    # Fixed write-once 'opened-judge' in seal-v6.json's folder, NO mkdir
    opened_marker = seal_json.resolve().parent / OPENED_MARKER_NAME
    with open(opened_marker, "xb") as fh:
        fh.write(b"marks opened once\n")

    key_rows = [json.loads(line) for line in keys_judge_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    items = join_scores_with_keys_in_memory(score_rows, key_rows)

    return _evaluate_stage2_core(
        items,
        n_boot=PRODUCTION_BOOT_B,
        seed=PRODUCTION_SEED,
        margin=PRODUCTION_MARGIN,
        verified_binding=verified,
    )


def main(argv: list[str] | None = None) -> int:
    # Locked CLI: no --margin, --boot, --seed, --items-jsonl, or --opened-marker overrides exist
    ap = argparse.ArgumentParser(
        description="G1 v6.5 locked Stage 2 aggregate evaluator (MARGIN=0.020, BOOT=4000, SEED=20270101 fixed)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    pj = sub.add_parser("judge", help="Evaluate Stage 2 N_judge with sealed-record binding and fixed opened-judge marker")
    pj.add_argument("--scores-jsonl", type=pathlib.Path, required=True, help="Unlabeled stage2_scores.jsonl")
    pj.add_argument("--keys-judge-jsonl", type=pathlib.Path, required=True, help="Sealed keys-judge-{1250|1400}.jsonl in seal-v6.json dir")
    pj.add_argument("--binding-json", type=pathlib.Path, required=True, help="stage2_binding.json from stage2-score")
    pj.add_argument("--sealed-record-json", type=pathlib.Path, required=True, help="sealed_record.json built by the independent reviewer from prior posted commitments")
    pj.add_argument("--seal-json", type=pathlib.Path, required=True, help="Host split seal-v6.json")
    pj.add_argument("--out", type=pathlib.Path, default=None, help="Write-once aggregate verdict JSON output path")

    pe = sub.add_parser("early-stop", help="Emit frozen early-stop verdict when no state block joins on N_fit")
    pe.add_argument("--frozen-fit-json", type=pathlib.Path, required=True)
    pe.add_argument("--out", type=pathlib.Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "judge":
        res = evaluate_stage2_locked(
            scores_jsonl=args.scores_jsonl,
            keys_judge_jsonl=args.keys_judge_jsonl,
            binding_json=args.binding_json,
            sealed_record_json=args.sealed_record_json,
            seal_json=args.seal_json,
        )
    else:
        meta = json.loads(args.frozen_fit_json.read_text(encoding="utf-8"))
        res = make_early_stop_verdict(meta)

    txt = json.dumps(res, indent=2, ensure_ascii=True) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "xb") as fh:
            fh.write(txt.encode("ascii"))
    else:
        sys.stdout.write(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
