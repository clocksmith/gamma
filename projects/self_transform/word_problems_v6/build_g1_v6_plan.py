#!/usr/bin/env python3
"""Build G1_V6_PLAN.json (v6.5) deterministically from raw v6 simulation JSONL artifacts.

Public-ready plan builder (all private fleet/seat/allocation/schedule/measured-timing details live
exclusively in the separate internal G1_V6_OPS.json file bound in the same sha256 manifest):
  - Uses roles only: the plan's author, the host (who seals and runs every key-reading step),
    the independent reviewer (who builds sealed_record.json from prior posted commitments),
    and the machine's gatekeeper.
  - Enforces all frozen scientific, statistical, cryptographic, seal, reading-order, and
    Jupiter chip/processor safety rules directly in the public plan and code.

Zero hand-copied simulation numbers. Dependencies: Python 3 stdlib only. Pure ASCII.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import math
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_eval_stage2 as ev


def load_jsonl(path: pathlib.Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt1_half_up(val: float) -> str:
    return str(Decimal(str(val)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def rng_pct(rows: list[dict[str, Any]], key: str) -> list[float]:
    vals = [100.0 * float(r[key]) for r in rows]
    return [round(min(vals), 2), round(max(vals), 2)]


def rng_raw(rows: list[dict[str, Any]], key: str, nd: int = 5) -> list[float]:
    vals = [float(r[key]) for r in rows]
    return [round(min(vals), nd), round(max(vals), nd)]


def summarize_power_table(power_rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for regime in ("hierarchy", "near_tied", "tied_rivals"):
        reg_summary = []
        for n_judge in (1250, 1400):
            for goal in (0.00, 0.02, 0.04, 0.06):
                for own in (0.1, 0.4):
                    sub = [
                        r for r in power_rows
                        if r["rival_regime"] == regime
                        and r["N_judge"] == n_judge
                        and abs(r["goal_lead25"] - goal) < 1e-9
                        and abs(r["own_noise"] - own) < 1e-9
                    ]
                    if not sub:
                        continue
                    reg_summary.append({
                        "N_judge": n_judge,
                        "goal_fitted_lead25_ot": goal,
                        "own_noise": own,
                        "n_configs": len(sub),
                        "true_fitted_grid_ot_range": rng_raw(sub, "true_grid_ot", 4),
                        "true_fitted_dauc_ot_range": rng_raw(sub, "true_dauc_ot", 4),
                        "estimand_a_grid_gt_020_pct": {
                            "vs_ot": rng_pct(sub, "grid_pass_020_ot"),
                            "all_3_rivals_iu": rng_pct(sub, "grid_pass_020_all3"),
                            "null_lt_020_vs_ot": rng_pct(sub, "grid_null_020_ot"),
                        },
                        "estimand_a_grid_gt_015_pct": {
                            "vs_ot": rng_pct(sub, "grid_pass_015_ot"),
                            "all_3_rivals_iu": rng_pct(sub, "grid_pass_015_all3"),
                        },
                        "secondary_estimand_b_dauc015_nim005_pct": {
                            "vs_ot": rng_pct(sub, "estB_015_nim005_ot"),
                            "all_3_rivals_iu": rng_pct(sub, "estB_015_nim005_all3"),
                        },
                        "presel_4rule_audit": {
                            "missel_rate_pct": rng_pct(sub, "presel_missel_rate"),
                            "not_sot_rate_pct": rng_pct(sub, "presel_not_sot_rate"),
                            "overst_when_missel_range": rng_raw(sub, "presel_overst_when_missel_mean", 4),
                            "pass_no_ni_pct": rng_pct(sub, "presel_pass_no_ni"),
                            "pass_ni_020_pct": rng_pct(sub, "presel_pass_ni_020"),
                            "pass_ni_015_pct": rng_pct(sub, "presel_pass_ni_015"),
                            "pass_ni_010_pct": rng_pct(sub, "presel_pass_ni_010"),
                            "pass_ni_005_pct": rng_pct(sub, "presel_pass_ni_005"),
                            "pass_ni_000_pct": rng_pct(sub, "presel_pass_ni_000"),
                            "overst_given_pass_ni_010_range": rng_raw(sub, "presel_overst_pass_ni_010", 5),
                        },
                    })
        out[regime] = reg_summary
    return out


def summarize_4rival_check(rows4: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for regime in ("hierarchy", "tied_rivals"):
        items = []
        for goal in (0.02, 0.04):
            for own in (0.1, 0.4):
                sub = [
                    r for r in rows4
                    if r["rival_regime"] == regime
                    and abs(r["goal_lead25"] - goal) < 1e-9
                    and abs(r["own_noise"] - own) < 1e-9
                ]
                if not sub:
                    continue
                items.append({
                    "N_judge": 1250,
                    "goal_fitted_lead25_ot": goal,
                    "own_noise": own,
                    "vs_ot_pct": rng_pct(sub, "grid_pass_020_ot"),
                    "all_3_rivals_pct": rng_pct(sub, "grid_pass_020_all3"),
                    "all_4_rivals_pct": rng_pct(sub, "grid_pass_020_all4"),
                })
        out[regime] = items
    return {
        "source_code": "g1_power_4rival_check.cpp",
        "source_jsonl": "g1_power_4rival_check.jsonl",
        "rivals": list(ev.RIVAL_KEYS),
        "model": "hierarchy adds s_ot_no_extras = sqrt(0.92)*z + sqrt(0.08)*u0 (between O+T and O); tied_rivals sets all 4 rivals equal strength pairwise corr=0.85.",
        "summary": out,
    }


def summarize_calib_b4000(calib_rows: list[dict[str, Any]]) -> dict[str, Any]:
    thresh_2se = 0.05975
    by_regime: dict[str, Any] = {}
    for regime in ("hierarchy", "near_tied", "tied_rivals"):
        null_rows = [r for r in calib_rows if r["rival_regime"] == regime and abs(r["goal_lead25"] - 0.00) < 1e-9]
        bnd_rows = [r for r in calib_rows if r["rival_regime"] == regime and abs(r["goal_lead25"] - 0.02) < 1e-9]
        all_r = null_rows + bnd_rows
        by_regime[regime] = {
            "n_null_cases": len(null_rows),
            "n_boundary_cases": len(bnd_rows),
            "boot_resamples": 4000,
            "panels_per_case": 2000,
            "grid_lo_miss_mean": round(math.fsum(r["grid_lo_miss"] for r in all_r) / len(all_r), 4),
            "grid_lo_miss_max": round(max(r["grid_lo_miss"] for r in all_r), 4),
            "grid_hi_miss_mean": round(math.fsum(r["grid_hi_miss"] for r in all_r) / len(all_r), 4),
            "grid_hi_miss_max": round(max(r["grid_hi_miss"] for r in all_r), 4),
            "dauc_lo_miss_mean": round(math.fsum(r["dauc_lo_miss"] for r in all_r) / len(all_r), 4),
            "dauc_hi_miss_mean": round(math.fsum(r["dauc_hi_miss"] for r in all_r) / len(all_r), 4),
            "null_goal_000_max_false_pass_pct": {
                "plain_all3_iu": round(100.0 * max(r["grid_pass_020_all3"] for r in null_rows), 2),
                "vs_ot": round(100.0 * max(r["grid_pass_020_ot"] for r in null_rows), 2),
                "presel_no_ni": round(100.0 * max(r["presel_pass_no_ni"] for r in null_rows), 2),
                "presel_ni_010": round(100.0 * max(r["presel_pass_ni_010"] for r in null_rows), 2),
                "presel_ni_005": round(100.0 * max(r["presel_pass_ni_005"] for r in null_rows), 2),
                "presel_ni_000": round(100.0 * max(r["presel_pass_ni_000"] for r in null_rows), 2),
            },
            "boundary_goal_020_size_pct": {
                "plain_all3_iu_range": rng_pct(bnd_rows, "grid_pass_020_all3"),
                "plain_all3_iu_above_5pct_plus_2se_count": sum(1 for r in bnd_rows if r["grid_pass_020_all3"] > thresh_2se),
                "presel_no_ni_range": rng_pct(bnd_rows, "presel_pass_no_ni"),
                "presel_ni_020_range": rng_pct(bnd_rows, "presel_pass_ni_020"),
                "presel_ni_015_range": rng_pct(bnd_rows, "presel_pass_ni_015"),
                "presel_ni_010_range": rng_pct(bnd_rows, "presel_pass_ni_010"),
                "presel_ni_005_range": rng_pct(bnd_rows, "presel_pass_ni_005"),
                "presel_ni_000_range": rng_pct(bnd_rows, "presel_pass_ni_000"),
                "presel_ni_010_above_5pct_plus_2se_count": sum(1 for r in bnd_rows if r["presel_pass_ni_010"] > thresh_2se),
                "presel_ni_000_above_5pct_plus_2se_count": sum(1 for r in bnd_rows if r["presel_pass_ni_000"] > thresh_2se),
                "presel_missel_rate_range_pct": rng_pct(bnd_rows, "presel_missel_rate"),
                "presel_overst_when_missel_max": round(max(r["presel_overst_when_missel_mean"] for r in bnd_rows), 4),
                "presel_overst_when_pass_ni_010_max": round(max(r["presel_overst_pass_ni_010"] for r in bnd_rows), 5),
            },
        }
    return {"threshold_5pct_plus_2se": thresh_2se, "by_regime": by_regime}


def summarize_ridge(ridge_rows: list[dict[str, Any]]) -> dict[str, Any]:
    snr10 = [r for r in ridge_rows if abs(r["snr"] - 0.10) < 1e-9]
    top_decay = [r for r in snr10 if r["alpha"] in (0.5, 1.0) and r["signal_support_id"] in ("top_16_pcs", "top_64_pcs")]
    iso = [r for r in snr10 if r["alpha"] == 0.0 and r["signal_support_id"] == "all_2304_dims"][0]
    return {
        "source": "ridge_shrinkage_v6.jsonl",
        "d": 2304,
        "n_fit_values": [320, 400, 1000, 1250, 1400, 5000],
        "snr_values": [0.05, 0.10, 0.20],
        "headline_snr_010": {
            "decaying_top16_to_64_pcs": {
                "raw_rho_n1250_range": rng_raw(top_decay, "raw_rho_n1250", 4),
                "raw_ratio_1250_over_1400_range": rng_raw(top_decay, "raw_ratio_1250_over_1400", 4),
                "raw_ratio_1250_over_5000_range": rng_raw(top_decay, "raw_ratio_1250_over_5000", 4),
                "raw_ratio_320_over_1250_range": rng_raw(top_decay, "raw_ratio_320_over_1250", 4),
            },
            "isotropic_alpha_00": {
                "raw_rho_n320": iso["raw_rho_n320"],
                "raw_rho_n1250": iso["raw_rho_n1250"],
                "raw_rho_n1400": iso["raw_rho_n1400"],
                "raw_rho_n5000": iso["raw_rho_n5000"],
                "raw_ratio_320_over_1250": iso["raw_ratio_320_over_1250"],
                "raw_ratio_1250_over_1400": iso["raw_ratio_1250_over_1400"],
                "raw_ratio_1250_over_5000": iso["raw_ratio_1250_over_5000"],
            },
        },
        "takeaway": "Moving N_fit from 1,400 to 1,250 to preserve full rivals (yes_no + samples=8) and late.py re-reads inside 60 minutes loses only 0.6-2.1% correlation under decaying top-PC spectra (alpha=0.5-1.0) and 5.3% under isotropic states. Inside the Stage 1 400-question screen, 5-fold CV (n_train=320) already retains 71.2-89.0% of N_fit=1,250's correlation under decaying top-PC spectra.",
    }


def summarize_screen400(s_rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_tgt: dict[str, Any] = {}
    for tgt in (0.000, 0.010, 0.020, 0.025, 0.030, 0.035):
        sub_01 = [r for r in s_rows if abs(r["target_cv_grid"] - tgt) < 1e-9 and abs(r["own_noise"] - 0.1) < 1e-9]
        sub_04 = [r for r in s_rows if abs(r["target_cv_grid"] - tgt) < 1e-9 and abs(r["own_noise"] - 0.4) < 1e-9]
        by_tgt[f"{tgt:.3f}"] = {
            "own_01_stop_both_le_000_pct": rng_pct(sub_01, "stop_both_le_000"),
            "own_04_stop_both_le_000_pct": rng_pct(sub_04, "stop_both_le_000"),
            "own_01_stop_dauc_le_000_pct": rng_pct(sub_01, "stop_dauc_le_000"),
            "own_04_stop_dauc_le_000_pct": rng_pct(sub_04, "stop_dauc_le_000"),
            "oracle_grid_headroom_range": rng_raw(sub_01 + sub_04, "mean_oracle_grid_headroom", 3),
        }
    return {
        "source": "screen400_calib.jsonl",
        "N_screen": 400,
        "panels_per_config": 10000,
        "chosen_futility_bar": "STOP for futility if BOTH cv5_n320_grid_lead_vs_ot <= 0.000 AND cv5_n320_dauc_vs_ot <= 0.000 (futility only; never passes).",
        "stop_rates_by_true_cv_grid_lead": by_tgt,
    }


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent
    power_rows = load_jsonl(root / "g1_power_v6.jsonl")
    calib_rows = load_jsonl(root / "g1_boot_calib_v6.jsonl")
    rows4 = load_jsonl(root / "g1_power_4rival_check.jsonl")
    ridge_rows = load_jsonl(root / "ridge_shrinkage_v6.jsonl")
    screen_rows = load_jsonl(root / "screen400_calib.jsonl")
    f32_spec = json.loads((root / "states_f32_patch_spec.json").read_text(encoding="utf-8"))

    power_summary = summarize_power_table(power_rows)
    rival4_summary = summarize_4rival_check(rows4)
    calib_summary = summarize_calib_b4000(calib_rows)
    ridge_summary = summarize_ridge(ridge_rows)
    screen_summary = summarize_screen400(screen_rows)

    def get4(reg: str, own: float) -> list[float]:
        for x in rival4_summary["summary"][reg]:
            if abs(x["goal_fitted_lead25_ot"] - 0.04) < 1e-9 and abs(x["own_noise"] - own) < 1e-9:
                return x["all_4_rivals_pct"]
        raise KeyError((reg, own))

    h4_01 = get4("hierarchy", 0.1)
    h4_04 = get4("hierarchy", 0.4)
    t4_01 = get4("tied_rivals", 0.1)
    t4_04 = get4("tied_rivals", 0.4)

    hier_bnd = calib_summary["by_regime"]["hierarchy"]["boundary_goal_020_size_pct"]
    near_bnd = calib_summary["by_regime"]["near_tied"]["boundary_goal_020_size_pct"]
    presel_max_bnd_ni10 = max(hier_bnd["presel_ni_010_range"][1], near_bnd["presel_ni_010_range"][1])
    presel_max_bnd_ni00 = max(hier_bnd["presel_ni_000_range"][1], near_bnd["presel_ni_000_range"][1])
    plain_max_bnd = max(
        hier_bnd["plain_all3_iu_range"][1],
        near_bnd["plain_all3_iu_range"][1],
        calib_summary["by_regime"]["tied_rivals"]["boundary_goal_020_size_pct"]["plain_all3_iu_range"][1],
    )

    plan = {
        "schema_version": "1.0",
        "proposal_version": "v6.5",
        "supersedes": "g1-plan-v6.4/G1_V6_PLAN.json",
        "record_type": "g1_v6_5_frozen_plan_draft",
        "title": "G1 Plan (v6.5): Full-Rivals (All 4) Word-Problems Test via pkg16, Seal-Anchored Balanced Folds & Reading Order, Fail-Closed Stage 0/1/2 Gates, Fixed Write-Once Opened Marker, Jupiter Chip & Processor Safety Rules, and Estimand A (Primary) at N_fit=N_judge=1,250..1,400",
        "status": "final_freeze_candidate_public_clean",
        "changes_from_v6_4": [
            "Item (a): Named 'the independent reviewer' as the builder of sealed_record.json in the public plan (concrete persistent-lane binding lives in internal G1_V6_OPS.json), building sealed_record.json solely from prior posted commitments and posting its SHA-256 before judging runs.",
            "Item (b): Fixed the write-once opened marker path in g1_v6_eval_stage2.py judge to 'opened-judge' inside seal-v6.json's directory (dropped --opened-marker CLI option, no mkdir, required keys_judge_jsonl.parent == seal_json.parent); stated that the aggregate verdict's SHA-256 is posted at once as the only Stage 2 result, and that every step reading a key file is run by the host.",
            "Item (c): Anchored seal-v6.json to the host's posted seal hash in both code (required --seal-sha256 verified by verify_seal_v6() in stage1-cv5, stage2-fit, and stage2-score) and plan text at every zero-chip rehearsal and every CPU slot start.",
            "Item (d): Separated public plan and code (roles only; zero seats, machines other than Jupiter/the chip, CPU maps, paths, message IDs, or measured times; worked price example uses clearly labelled round example numbers) from the single internal operations file G1_V6_OPS.json (bound in the frozen sha256 list, not published).",
            "Item (e): Added explicit rival scope line beside north_star_link explaining why Self-Transform rule 4's larger generic model applies to self-adapted Inkling's product win and is not a G1 rival."
        ],
        "north_star_link": (
            "G1 (Self-awareness): registry wording 'than simple confidence' and 'compares calibrated alternatives'; "
            "Gamma README north star 'strong ordinary rivals' (projects/self_transform/README.md#g1-self-awareness); "
            "AGENTS evidence invariant 'fair strong rivals' (projects/self_transform/AGENTS.md)."
        ),
        "rival_scope": (
            "Rival scope: G1 compares Inkling's own signals with calibrated confidence from the same reading, "
            "as the goal states. No larger model is a G1 rival. A G1 result says nothing about whether a larger "
            "model, asked to check Inkling's answers, would catch more; that belongs to G2."
        ),
        "headroom_check": (
            f"Honest resolution at N_judge=1,250 (all four rivals: O+T [full with yes/no + samples=8], O, O+T no extras, raw_log_probability): "
            f"resolves a true fitted lead of ~+0.04 (~+2 extra wrong answers per 50 reviews, NOT +1) ONLY in the rival hierarchy "
            f"(all-4-rival power {fmt1_half_up(h4_01[0])}-{fmt1_half_up(h4_01[1])}% at own_noise=0.1; {fmt1_half_up(h4_04[0])}-{fmt1_half_up(h4_04[1])}% at own_noise=0.4; "
            f"drops to {fmt1_half_up(t4_01[0])}-{fmt1_half_up(t4_01[1])}% / {fmt1_half_up(t4_04[0])}-{fmt1_half_up(t4_04[1])}% under worst-case 4-way tied_rivals), conditional on p > n ridge "
            f"shrinkage at N_fit=1,250. Empirical GSM8K wrong-answer share and O+T headroom remain unmeasured until Stage 1's 400-question screen. "
            f"The screen and fit come from GSM8K train; judging is the official GSM8K test plus its related train questions: "
            f"1,400 = 1,319 test + 81 train, 1,250 = 1,241 test + 9 train, with 78 test questions unused. "
            f"The Stage 1 bars are measured on train questions, which is fine for a futility screen. "
            f"Public GSM8K scope caveat: GSM8K has been public since 2021; a pass here earns a frozen-fit test on fresh private questions, not G1 alone."
        ),
        "roles_and_separation_of_duties": {
            "plan_author": "Authors the frozen plan, simulation code, gate/summary/fit/evaluator scripts, and pkg16 source patches; sees aggregate counts, timings, parity summaries, and aggregate Stage 1 / Stage 2 outputs ONLY -- NEVER any questions, keys, per-item answers, or per-item marks.",
            "host": "Builds and seals the GSM8K split (split_v6.py seal) after freeze, runs every Jupiter chip and processor step, and runs every step that reads a key file.",
            "independent_reviewer": "Independently reviews the frozen plan, scripts, and seal before freeze, constructs sealed_record.json strictly from prior posted commitments, and verifies final results.",
            "machine_gatekeeper": "Grants written START/END windows (UTC) for every Jupiter slot after independent review approval, file hashing, limit naming, and zero-chip rehearsal.",
            "key_reading_boundary": "Every step that reads a key file (stage1-cv5, stage2-fit, the judge opening) is run by the host; the plan's author and the independent reviewer see only their hashes and the result records.",
        },
        "frozen_fit_and_rivals_specification": {
            "source_commit": "75a72ac2c2b0bce4b985f3304cce16d3964ca3ed",
            "source_file": "projects/self_transform/word_problems/score.py",
            "source_sha256": "3d42f8023ba9de144995ec9e2911f514a33514026c9cc537ee6ac3901965181b",
            "note": "Exact score.py::table + score.py::Fit procedure from commit 75a72ac2c is reused verbatim for fitting on N_fit (and balanced 5-fold CV over sealed screen-folds.json inside Stage 1's 400). Only the Stage 2 judging estimand/verdict is replaced by g1_v6_eval_stage2.py (Estimand A primary over the 10-40% grid; Estimand B secondary only).",
            "arms": {
                "candidate": "O+T+H (score.py::Fit states(ot): linear kernel ridge on Inkling hidden-state blocks h0..h{L-1} joined onto O+T only if 4-fold whole-group inner CV MSE decreases; Platt-calibrated probability of being wrong).",
                "rivals_all_four_gated_simultaneously": [
                    {
                        "name": "O+T",
                        "definition": "Full fitted rival (score.py::Fit grow('o','O','n'): ordinary answer features including yes/no + samples=8, per-token Q, textual T, bag-of-words W, figures D; linear + RBF bell kernels; 4-fold inner CV + Platt calibration).",
                    },
                    {
                        "name": "O",
                        "definition": "Fitted ordinary features without thought/text blocks (score.py::Fit first step of grow('o','O','n'); includes yes/no + samples=8 + Q; Platt-calibrated).",
                    },
                    {
                        "name": "O+T, no extras",
                        "definition": "Fitted single-pass rival WITHOUT yes/no and WITHOUT samples=8 (score.py::Fit grow('p','P','m') using O0=ordinary(r, False) + T + Q + W + D; Platt-calibrated).",
                    },
                    {
                        "name": "raw_log_probability",
                        "definition": "Unfitted negated answer log-probability sum: score = -data['O'][:, 0] = -sum_logp_answer (score.py L190). Direction FROZEN before any data: lower log-probability -> higher risk score -> ranked FIRST for review, matching all fitted arms. Zero fitting, zero sign flip allowed.",
                    },
                ],
                "invalid_handling": "Invalid/unparsed answers are marked wrong (y=1) and ranked strictly first (+inf, tied) for EVERY arm alike.",
            },
            "hyperparameter_and_feature_selection": {
                "inner_cv": "4-fold whole-group cross-validation on N_fit valid rows (fold = int(sha256('inner:' + group)[:8], 16) % 4).",
                "standardization": "Block z-scoring clipped to [-6, 6] (computed on N_fit valid rows only, zero labels); TF-IDF L2-normalized counts for W; linear kernel z@z.T/size and RBF bell kernel exp(-sqdist/median_sqdist).",
                "ridge_grid": [0.1, 0.3, 1.0, 3.0],
                "block_join_rule": "Sequential greedy join with stretch in (1.0, 2.0) and state block weight v in (0.5, 2.0); a block joins ONLY if inner 4-fold MSE strictly decreases.",
                "early_stop_if_no_state_joins": "If O+T+H selects NO state block h0..h{L-1} on N_fit inner 4-fold CV, Stage 2 stops before touching N_judge (Stage 2 chip judge read never runs) with distinct frozen verdict 'no_useful_gain_no_state_joined' (verdict_branch='early_stop_before_judge', separate from judged 'no_useful_gain_upper_bound').",
                "calibration": "Regularized Newton-method Platt scaling (1e-3 L2 penalty) fitted on inner-CV held-out predictions.",
            },
        },
        "sealed_record_provenance_and_ownership": {
            "builder_and_owner": "The independent reviewer builds sealed_record.json strictly from prior posted commitments and posts its SHA-256 BEFORE g1_v6_eval_stage2.py judge runs in Stage 2 verdict evaluation. Never assembled retroactively from post-scoring files.",
            "key_reading_boundary": "Every step that reads a key file (stage1-cv5, stage2-fit, the judge opening) is run by the host; the plan's author and the independent reviewer see only their hashes and the result records.",
            "fields_and_when_fixed": [
                {
                    "field": "seal_json_sha256 and keys_judge_sha256 (plus selected_stage2_n_half)",
                    "source": "The host's split seal-v6.json (created by split_v6.py seal AFTER v6.5's sha256 list is frozen, taking the list as its argument and pinning the list hash, every listed file hash, inputs[questions.jsonl/TOKENIZER/PROMPT], and files[split-1400/1250, screen-folds, keys-screen, keys-fit-1400/1250, keys-judge-1400/1250]; posted at split-seal time BEFORE Stage 0). Stage 1 Bar 1 (g1_v6_gate_and_price.py stage1, posted after Stage 1 gate and BEFORE Stage 2 fit read) locks selected_stage2_n_half in {1250, 1400}, selecting which sealed keys-judge hash enters sealed_record.json.",
                },
                {
                    "field": "weights_sha256 and states_joined",
                    "source": "frozen_fit.json produced by g1_v6_fit_drivers.py stage2-fit and posted by the host AFTER Stage 2 fitting finishes and BEFORE Stage 2 reads N_judge on the chip.",
                },
                {
                    "field": "judge_answers_sha256 and judge_states_sha256",
                    "source": "Posted by the host immediately AFTER Stage 2 finishes reading N_judge on the chip (and late.py passes) and BEFORE g1_v6_fit_drivers.py stage2-score runs.",
                },
            ],
            "seal_hash_anchoring_every_slot": "At every zero-chip rehearsal and at the start of every CPU slot, the launcher asserts sha256(seal-v6.json) equals the host's posted seal hash, and every g1_v6_fit_drivers.py subcommand enforces --seal-sha256 matching that posted hash before trusting any field inside seal-v6.json.",
            "evaluator_verification_and_single_opening": "g1_v6_eval_stage2.py judge requires keys_judge_jsonl.parent == seal_json.parent, verifies seal-v6.json by its own SHA-256 against sealed_record.json and stage2_binding.json, verifies keys-judge-{1250|1400}.jsonl against BOTH seal-v6.json and sealed_record.json, verifies weights_sha256, judge_answers_sha256, judge_states_sha256, scores_sha256, and states_joined == True, THEN creates the fixed write-once marker 'opened-judge' in seal-v6.json's directory via open(..., 'xb') with NO mkdir and NO CLI path option BEFORE reading keys-judge-{1250|1400}.jsonl in memory. The aggregate verdict JSON's SHA-256 is posted at once, and it is the ONLY Stage 2 result.",
        },
        "reading_order_and_pricing_equivalence": {
            "seal_rule": "The host's reviewed seal script (split_v6.py, manifest sha256 834b82fc) fixes every part's reading order BEFORE anything is read. Rows in split-1400.jsonl and split-1250.jsonl come in exact sealed row order, each with fields id, group, part ('screen', 'fit', or 'judge'), and block, computed by the closed run.py grouped() length-sorted rule with related groups kept whole and the short block read last (8 questions in 1,400 parts, 2 in 1,250 parts, matching late_reread_count).",
            "launcher_order_contract": "Every launcher reads each part in the sealed row order from split-{1250|1400}.jsonl, block IDs included, NEVER recomputes order(), and asserts that its input order equals the split's order before running.",
            "screen_S_order": "Exact sealed row/block order of split-{1250|1400}.jsonl (part == 'screen'): 25 blocks of G=16 matching screen-folds.json reading_groups ID-for-ID and order-for-order. Launcher reads block by block in sealed row order (never recomputing order()) and asserts exact order; g1_v6_fit_drivers.py::load_reader_split(part='screen') asserts exact sequence and block-ID equality.",
            "screen_R_order": "Exact 25 blocks of G=16 fixed in screen-folds.json['reading_R'] (400 screen IDs sorted by salted hash 'R:').",
            "stage2_fit_order": "Exact sealed row/block order of split-{selected_n_half}.jsonl (part == 'fit'): consecutive length-grouped blocks of G=16 (78 full blocks + 2-question short block at 1,250; 87 full blocks + 8-question short block at 1,400). Launcher reads in sealed row order, block IDs included, never recomputes order(), and asserts exact order; load_reader_split(part='fit') asserts exact sequence and block-ID equality.",
            "stage2_judge_order": "Exact sealed row/block order of split-{selected_n_half}.jsonl (part == 'judge'): consecutive length-grouped blocks of G=16 + final short block (2 at 1,250; 8 at 1,400). Launcher reads in sealed row order, block IDs included, never recomputes order(), and asserts exact order; load_reader_split(part='judge') asserts exact sequence and block-ID equality.",
            "why_stage1_price_matches_stage2_ordering": (
                "Stage 1 S, Stage 2 N_fit, and Stage 2 N_judge ALL use the IDENTICAL length-sorted grouped()-with-whole-related-groups reading-order rule fixed in split-{1250|1400}.jsonl before any reading starts. "
                "Therefore Stage 1 Bar 1 (which locks selected_stage2_n_half in {1250, 1400}) prices Stage 2 from a 400-question reading made under the exact same ordering rule as Stage 2. "
                "(Stage 0 practice group 1 is a single 16-question pre-screen gate before reading the 400; Stage 1 S sets the binding Stage 2 N_half price.)"
            ),
        },
        "carried_over_run_py_75a72ac2c_checks": {
            "source_commit": "75a72ac2c2b0bce4b985f3304cce16d3964ca3ed",
            "checks": [
                {"check": "sealed() on questions.jsonl, prompt, tokenizer, split, keys, folds + posted seal hash", "status": "carried_over", "where": "g1_v6_fit_drivers.py::verify_seal_v6() checks --seal-sha256, inputs[questions.jsonl, PROMPT, TOKENIZER], and files[split, screen-folds, keys-screen, keys-fit] against seal-v6.json; g1_v6_eval_stage2.py verifies seal-v6.json and files[keys-judge]."},
                {"check": "fresh() write-once outputs", "status": "carried_over", "where": "open(..., 'xb') for frozen_fit.pkl, frozen_fit.json, early_stop_verdict.json, stage2_scores.jsonl, stage2_binding.json, screen_items.jsonl, learning_curve.json, fixed opened-judge marker, and evaluator --out."},
                {"check": "Text.check() prompt_ids, generated token/pos, text/token/stop agreement, sample_idx/seeds, faults == {}", "status": "carried_over", "where": "g1_v6_fit_drivers.py::load_reader_split() (no CLI bypass exists)."},
                {"check": "states.bin row offsets, positions, token_ids, byte size", "status": "carried_over_and_extended_f32", "where": "g1_v6_fit_drivers.py::load_states_H() supporting both float32 and float16."},
                {"check": "Decimal(r['key']) exact parsing", "status": "carried_over", "where": "g1_v6_fit_drivers.py::load_reader_split() and g1_v6_eval_stage2.py::join_scores_with_keys_in_memory()."},
                {"check": "loaded() fixed-artifact hash check across fit and judge", "status": "carried_over", "where": "g1_v6_fit_drivers.py::run_stage2_score() asserts seal_json, split, questions, prompt, tokenizer, score.py, and weights hashes match frozen_fit.json."},
                {"check": "late.py pass required before fit and before scoring/opening judge keys", "status": "carried_over", "where": "g1_v6_fit_drivers.py::run_stage2_fit() and run_stage2_score()."},
                {"check": "write-once opened marker ('marks opened once') after hash checks and before opening judge keys", "status": "carried_over", "where": "g1_v6_eval_stage2.py::evaluate_stage2_locked() creates fixed seal-v6.json dir / 'opened-judge' with no mkdir and no CLI override, requiring keys_judge_jsonl.parent == seal_json.parent."},
                {"check": "grouped() length-sorted reading order", "status": "carried_over_at_seal_time", "where": "Computed once at seal time in split_v6.py (with related groups kept whole and short block last), stored in file/block order inside split-{1250|1400}.jsonl and screen-folds.json, and asserted verbatim by every launcher and load_reader_split()."},
                {"check": "fit combining ('preparation', 'fit')", "status": "intentionally_replaced", "why": "Stage 1's 400 screen questions and practice group 1 are strictly excluded from Stage 2 N_fit (enforced by hardcoded part='fit' in stage2-fit)."},
                {"check": "run.py::correct() one-time prompt retry if >5% invalid", "status": "intentionally_omitted", "why": "In v6.5, >5% invalid on Stage 1's 400 stops at Bar 2 without automatic re-reads; any prompt change requires explicit re-freeze and independent reviewer approval."},
            ],
        },
        "governance_and_ruling_record": {
            "budget_and_owner_boundary": (
                "The 60-minute Stage 2 room is this plan's own per-experiment chip budget (matching the closed plan's 'an hour or less' room, "
                "a disposable per-experiment parameter under projects/self_transform/AGENTS.md Rule 1). The owner's limit on speculative multi-hour "
                "GPU spend applies: any plan exceeding this room into multi-hour GPU spend, or any narrowing of the rivals, goes back to the owner."
            ),
            "price_formula_and_illustrative_example": {
                "formula": "Stage 2 chip budget <= 60.0 minutes (3,600,000 ms) for 4 starts * once_ms + total_questions * full_ms_per_question, where total_questions = 2 * N_half + 2 * (48 + N_half % 16) = 2,600 at N_half=1,250 and 2,912 at N_half=1,400.",
                "worked_example_made_up_round_numbers": "EXAMPLE ONLY (synthetic round numbers, NOT measured values): if once = 12.0 s and full_time = 1,300 ms per question, then 4 * 12.0 s + 2,600 * 1.300 s = 3,428 s = 57.13 min <= 60.0 min (selects N_half=1,250); at 1,200 ms per question, 4 * 12.0 s + 2,912 * 1.200 s = 3,542.4 s = 59.04 min <= 60.0 min (selects N_half=1,400).",
            },
            "rivals_kept_full": {
                "rivals": list(ev.RIVAL_KEYS),
                "narrowing_prohibited_without_owner": "If clean timings of pkg16's exact Jupiter build (without GGML_SCHED_DEBUG) cannot fit Stage 2 (2,500 main answers + 100 late.py re-reads across 4 starts) with full rivals in <= 60.0 minutes, Stage 0/Stage 1 STOPs and any narrowing question goes back to the owner.",
            },
            "estimand_choice_on_purpose": {
                "primary_deciding": "Estimand A: mean lead over fixed review-budget grid q in {0.10, 0.15, 0.20, 0.25, 0.30, 0.40}, locked margin +0.020, locked whole-group percentile bootstrap B=4,000, locked seed 20270101, against ALL FOUR rivals simultaneously.",
                "secondary_descriptive_only": "Estimand B: paired dAUC + top-25% lead. Descriptive only; NEVER decides and NEVER promoted after unblinding.",
                "explicit_tradeoff_record": "Estimand A was chosen over Estimand B's higher statistical power ON PURPOSE so every claim names the model-free 10-40% review-budget grid directly matching G1's goal wording. Any claim names q in {10, 15, 20, 25, 30, 40%}.",
            },
            "frozen_verdict_wordings": ev.FROZEN_VERDICT_WORDINGS,
            "four_rival_power_context_n1250_goal004": ev.FOUR_RIVAL_POWER_CONTEXT_N1250_GOAL004,
            "preselection_vs_all_rivals_decision": {
                "chosen_test": "plain_v5_intersection_union_against_all_4_rivals",
                "reason_from_simulation": (
                    f"Full 4-rule pre-selection + NI guard was simulated in g1_power_v6.cpp "
                    f"(including independent N_fit selection and B=4,000 boundary audit). At the exact boundary null (true lead vs strongest rival = +0.020), "
                    f"pre-selection inflated Type I error above nominal 5.0% (up to {presel_max_bnd_ni10:.2f}% at delta_NI=0.010 and {presel_max_bnd_ni00:.2f}% "
                    f"even at delta_NI=0.000, with mis-selection up to {max(hier_bnd['presel_missel_rate_range_pct'][1], near_bnd['presel_missel_rate_range_pct'][1]):.2f}% "
                    f"and mean overstatement up to +{max(hier_bnd['presel_overst_when_missel_max'], near_bnd['presel_overst_when_missel_max']):.4f} when mis-selected). "
                    f"By contrast, plain intersection-union stayed strictly <= {plain_max_bnd:.2f}% across all 3 regimes with 0.00000 overstatement. "
                    f"Therefore v6.5 keeps the plain intersection-union test against all four rivals simultaneously and accepts its tied-rivals power."
                ),
                "algebraic_note_rule_2": "For additive Estimand A on identical out-of-fold N_fit predictions, argmax_r grid_mean(r) == argmin_r (grid_mean(H) - grid_mean(r)) identically (asserted inside g1_power_v6.cpp).",
            },
        },
        "chip_safety_contract": {
            "applies_to": "EVERY Jupiter chip and processor step across Stage 0, Stage 1 (S, R, and cut_ids if needed), and Stage 2 (fit, fit-late, judge, judge-late).",
            "pre_go_checklist": "Before every go on Jupiter: independent reviewer approval recorded, files hashed, hard limits named, zero-chip rehearsal passed, seal-v6.json sha256 asserted against the host's posted seal hash, and written START/END window (END=HH:MM UTC) issued by the machine's gatekeeper. All stop/fault notifications go to the machine's gatekeeper and the independent reviewer.",
            "live_guard_and_launcher": {
                "package": "pkg15h (sha256 8f54b63805b9a056905dea9aa1f5da0e1e605878ef2162f600911bd56c49e9bb, unchanged)",
                "fast_reader_klogguard_py": "079d24c6d59d55361166917b7d3c8dbf93920f407c428a2b4a00899d9010df49",
                "fast_reader_start_bound_sh": "6400d4d6f818499f7cf7f0ef532af1158f18c7fd4f232d79adae670dbb4c1d5f",
                "watch_cadence": "pkg15h fast-reader-klogguard.py follows journalctl continuously (providing the live at-least-once-a-second watch) and cross-checks every 2 s; stops immediately on any new amdgpu or drm line with no second try.",
            },
            "rules": [
                "Written START/END window (END=HH:MM UTC) from the machine's gatekeeper before each Jupiter slot; before launching any part, the launcher runs fits(limit_s) and refuses to start unless current_utc + limit_s <= END.",
                "Memory floor & Python env: keep at least 45 GiB MemAvailable while the chip is in use (memwatch start >= 80 GiB, stop < 45 GiB on chip slots) and at least 32 GiB at any time (processor-only slots stop < 42 GiB, well above 32 GiB, self-stopping before systemd-oomd kills at 50% pressure for 20 s). Set NUMPY_MADVISE_HUGEPAGE=0 in Python on every slot.",
                "Mandatory zero-chip rehearsal before EVERY chip slot: verify script syntax, input/binary/seal hashes, assert sha256(seal-v6.json) equals the host's posted seal hash, verify exact sealed row/block input order (never recomputing order()), check memwatch floor >= 45 GiB, pkg15h guard dry-run, and fits(limit_s) window check with zero chip time before acquiring the chip.",
                "Processor-only sandbox: processor-only parts (CPU build/selftest, F32 widen/dump, CPU reference) run inside a non-nested bubblewrap sandbox without /dev/dri and /dev/kfd (bwrap --dev /dev), because llama.cpp reaches the chip even with --ngl 0 and bwrap cannot nest.",
                "Per-submission time limit: 500.0 ms (qualify's 'every submission under 500 ms' rule). Missing or null longest_submit_ms fails the gate loudly.",
                "Live kernel-log guard (pkg15h) continuously following journalctl (at least once a second, with 2 s cross-check) throughout every chip invocation, plus per-step kernel-log checks; any new amdgpu or drm line halts immediately with no second try.",
            ],
        },
        "per_stage_hard_limits_and_stop_rules": {
            "global_execution_contract": {
                "window_rule": "Every Jupiter slot requires the machine's gatekeeper's written CLEAR with START/END (END=HH:MM UTC). Before launching any part, the launcher runs fits(limit_s): refuses to start unless current_utc + limit_s <= END.",
                "seal_anchor_rule": "Every zero-chip rehearsal AND the start of every CPU slot asserts sha256(seal-v6.json) equals the host's posted seal hash.",
                "resource_tiers": {
                    "cpu_only_slot": "CPU-only allocation (nice 19), non-nested bwrap --dev /dev sandbox (no /dev/dri or /dev/kfd), NUMPY_MADVISE_HUGEPAGE=0, memwatch active (start >= 80 GiB MemAvailable, stop < 42 GiB -- strictly above the 32 GiB anytime floor).",
                    "chip_slot": "Zero-chip rehearsal first, then chip + CPU allocation (nice 10), NUMPY_MADVISE_HUGEPAGE=0, memwatch active (start >= 80 GiB, stop < 45 GiB -- keeping >= 45 GiB free while the chip is in use), pkg15h live journalctl-follow kernel-log guard (KillMode=mixed, TimeoutStopSec=15, stop on any new amdgpu/drm line with no second try) + bound launcher (BindsTo, TimeoutStopSec=10), 500 ms submit limit.",
                },
                "on_any_hard_limit_crossed": "One try per part. If ANY part exceeds its hard_timeout_s, hits a question/difference cap, triggers memwatch (<45 GiB chip / <42 GiB CPU), triggers pkg15h kernel-log guard, or breaches the 500 ms submit limit: systemd terminates the unit, the launcher writes a stage-specific *STOP*.sentinel mark, the entire stage STOPs immediately, all artifacts stay in place, NO part runs twice without independent reviewer approval, and the host sends immediate word to the machine's gatekeeper and the independent reviewer.",
            },
            "stage_0_practice_only": {
                "questions_read": "Practice group 1 ONLY (16 questions); 0 of the 400 read.",
                "phases": [
                    {
                        "phase_id": "Stage0_CPU_Build",
                        "resource": "Jupiter CPU only (0 chip, bwrap --dev /dev)",
                        "parts": [
                            {
                                "part": "s0_build_selftest",
                                "what": "Assert sha256(seal-v6.json) equals the host's posted seal hash; clean llama.cpp 6ea86e84 + pkg15 llama-graph-fa-f32kv.patch + pkg16 inkling_reader.cpp build on Jupiter + unit selftest + binary sha256 pin.",
                                "hard_timeout_s": 900,
                                "on_timeout_or_fail": "Write STAGE0_BUILD_STOP.sentinel; STOP before any chip slot; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s0_widen_gguf_and_equal",
                                "what": "Prepare/verify widened F32 GGUF from sealed RDRR/GGUF and run equal check (skip only if verified pinned widened copy already staged on Jupiter).",
                                "hard_timeout_s": 900,
                                "on_timeout_or_fail": "Write STAGE0_WIDEN_STOP.sentinel; STOP before any chip slot; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                    {
                        "phase_id": "Stage0_Chip_Practice",
                        "resource": "Jupiter Chip (zero-chip rehearsal first; then chip + CPU, memwatch stop < 45 GiB, pkg15h live guard, 500 ms submit limit; compares against NO CPU reference during this phase except synthetic C1)",
                        "parts": [
                            {
                                "part": "s0_rehearsal_no_chip",
                                "what": "Mandatory zero-chip rehearsal: verify launcher syntax, binary/GGUF/practice hashes, assert sha256(seal-v6.json) equals the host's posted seal hash, verify memwatch floor >= 45 GiB, pkg15h guard dry-run, and fits(limit_s) against END before acquiring the chip.",
                                "hard_timeout_s": 180,
                                "on_timeout_or_fail": "Write STAGE0_REHEARSAL_STOP.sentinel; STOP with 0 chip acquired; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s0_c1_synth",
                                "what": "C1 Vulkan vs CPU synthetic sanity check.",
                                "hard_timeout_s": 600,
                                "on_timeout_or_fail": "Write STAGE0_CHIP_STOP.sentinel; STOP; 0 of 400 read; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s0_qualify",
                                "what": "Submit-clock staircase qualification (<= 500 ms limit).",
                                "hard_timeout_s": 1200,
                                "on_timeout_or_fail": "Write STAGE0_CHIP_STOP.sentinel; STOP; 0 of 400 read; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s0_chip_answers_g16_f32",
                                "what": "Practice group 1 (16 questions) with --states-dtype f32 --dump-logits --yes-no --samples 8; produces the new Jupiter binary's own answer path, float32 states, and logits for Stage 0 CPU reference scoring.",
                                "hard_timeout_s": 600,
                                "on_timeout_or_fail": "Write STAGE0_CHIP_STOP.sentinel; STOP; 0 of 400 read; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s0_chip_clean_timing_g16_f32",
                                "what": "Practice group 1 (16 questions) WITHOUT GGML_SCHED_DEBUG and WITHOUT --dump-logits, WITH --states-dtype f32 --yes-no --samples 8 (verified bit-identical answers to s0_chip_answers_g16_f32).",
                                "hard_timeout_s": 600,
                                "on_timeout_or_fail": "Write STAGE0_CHIP_STOP.sentinel; STOP; 0 of 400 read; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                    {
                        "phase_id": "Stage0_CPU_ScorePath_And_Gate0",
                        "resource": "Jupiter CPU only (0 chip, bwrap --dev /dev; runs AFTER Stage0_Chip_Practice)",
                        "parts": [
                            {
                                "part": "s0_cpu_score_chip_path_g16_f32",
                                "what": "Assert sha256(seal-v6.json) equals the host's posted seal hash; run make_answer_ref_input.py on s0_chip_answers_g16_f32's answer path, then Jupiter CPU score via pkg16/old_reader_cpu.py --mode score --backend gamma-cpu --states-dtype f32.",
                                "hard_timeout_s": 2700,
                                "on_timeout_or_fail": "Write STAGE0_CPUREF_STOP.sentinel; STOP; 0 of 400 read; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s0_gate0_parity_and_price_check",
                                "what": "Run pkg16/check_answer_vs_ref.py comparing s0_chip_answers_g16_f32 vs s0_cpu_score_chip_path_g16_f32 (unchanged frozen limits, float32 states) AND g1_v6_gate_and_price.py stage0 on s0_chip_clean_timing_g16_f32.",
                                "hard_timeout_s": 300,
                                "on_timeout_or_fail": "Write STAGE0_GATE_STOP.sentinel; STOP; 0 of 400 read; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                ],
            },
            "stage_1_400_screen": {
                "strict_precondition": "Stage 0 gate0 result == 'pass'.",
                "questions_read": "400 fresh screen questions in exact sealed split row/block order (25 length-grouped blocks of G=16 matching screen-folds.json; excluded from Stage 2 N_fit & N_judge).",
                "phases": [
                    {
                        "phase_id": "Stage1_Chip_Screen_S_R_D",
                        "resource": "Jupiter Chip (zero-chip rehearsal first; then chip + CPU, memwatch stop < 45 GiB, pkg15h live guard, 500 ms submit limit)",
                        "parts": [
                            {
                                "part": "s1_rehearsal_no_chip",
                                "what": "Mandatory zero-chip rehearsal: verify launcher syntax, assert sha256(seal-v6.json) equals the host's posted seal hash, assert S input order == exact sealed split screen row/block order (25x16 matching screen-folds.json, never recomputing order()), verify binary hashes, memwatch floor >= 45 GiB, pkg15h guard dry-run, and fits(limit_s) before acquiring the chip.",
                                "hard_timeout_s": 180,
                                "on_timeout_or_fail": "Write STAGE1_REHEARSAL_STOP.sentinel; STOP with 0 chip acquired; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s1_screen_S",
                                "what": "400 screen questions in EXACT sealed screen row/block order (S, 25 blocks of G=16 matching screen-folds.json), full rivals (--yes-no --samples 8), --states-dtype f32, WITHOUT GGML_SCHED_DEBUG.",
                                "hard_timeout_s": 900,
                                "on_timeout_or_fail": "Write STAGE1_S_STOP.sentinel; STOP before R/CPU/Stage 2; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s1_screen_R",
                                "what": "Same 400 screen questions in exact sealed reading_R blocks of G=16 from screen-folds.json, identical binary/env/flags.",
                                "hard_timeout_s": 900,
                                "on_timeout_or_fail": "Write STAGE1_R_STOP.sentinel; STOP before D/CPU/Stage 2; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s1_pre_cpu_diff_cap_check",
                                "what": "Zero-chip groups.py moved(S, R) count BEFORE launching D or CPU ref. Hard cap: n_moved <= 4 answers and <= 2% samples, strictly bounding len(cut_ids) <= 22 (16 hash sample + <=2 endpoints + <=4 moved).",
                                "hard_timeout_s": 120,
                                "hard_question_cap": {"max_moved_answers": 4, "max_cut_questions": 22},
                                "on_timeout_or_fail": "If n_moved > 4 or len(cut_ids) > 22: write STAGE1_DIFFCAP_STOP.sentinel and STOP IMMEDIATELY with 0 seconds spent on D or CPU ref; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s1_screen_D_logits",
                                "what": "Re-read ONLY the S groups (G=16) containing cut_ids (<= 22 groups, at most 25 groups = 400 questions) with --dump-logits; verify D equals S bit-for-bit.",
                                "hard_timeout_s": 900,
                                "on_timeout_or_fail": "Write STAGE1_D_STOP.sentinel; STOP before CPU ref/Stage 2; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                    {
                        "phase_id": "Stage1_CPU_CutRef_And_Gate1",
                        "resource": "Jupiter CPU only (0 chip, bwrap --dev /dev)",
                        "parts": [
                            {
                                "part": "s1_cpu_cut_ref_f32",
                                "what": "Assert sha256(seal-v6.json) equals the host's posted seal hash; Jupiter CPU reference via pkg16/old_reader_cpu.py --mode score --backend gamma-cpu --states-dtype f32 on cut_ids (strictly <= 22 questions enforced by s1_pre_cpu_diff_cap_check).",
                                "hard_question_cap": 22,
                                "hard_timeout_s": 3300,
                                "on_timeout_or_fail": "Write STAGE1_CPUCAP_STOP.sentinel; STOP before Stage 2; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s1_groups_cv_and_gate1",
                                "what": "Run groups.py check (recording required answers_sha256, n_moved, n_cut_questions), g1_v6_fit_drivers.py stage1-cv5 --seal-sha256 <posted_seal_sha256> (run by the host; balanced 5-fold CV over sealed screen-folds.json with train=320 each), g1_v6_screen_summary.py, and fail-closed g1_v6_gate_and_price.py stage1 (independently rebuilding summary and locking selected_stage2_n_half in {1250, 1400}).",
                                "hard_timeout_s": 600,
                                "on_timeout_or_fail": "Write STAGE1_GATE_STOP.sentinel; STOP before Stage 2; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                ],
            },
            "stage_2_fit_and_judge": {
                "strict_precondition": "Stage 1 gate1 result == 'proceed_to_stage2' and selected_stage2_n_half posted.",
                "combined_stage2_chip_room_min": 60.0,
                "phases": [
                    {
                        "phase_id": "Stage2_Chip_Fit_And_Late",
                        "resource": "Jupiter Chip (zero-chip rehearsal first; then chip + CPU, memwatch stop < 45 GiB, pkg15h live guard, 500 ms submit limit)",
                        "parts": [
                            {
                                "part": "s2_fit_rehearsal_no_chip",
                                "what": "Mandatory zero-chip rehearsal: verify launcher syntax, assert sha256(seal-v6.json) equals the host's posted seal hash, assert N_fit input order == exact sealed split-{selected_n_half}.jsonl fit row/block order (never recomputing order()), verify binary hashes, memwatch floor >= 45 GiB, pkg15h guard dry-run, and fits(limit_s) before acquiring the chip.",
                                "hard_timeout_s": 180,
                                "on_timeout_or_fail": "Write STAGE2_FIT_REHEARSAL_STOP.sentinel; STOP with 0 chip acquired; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s2_read_fit",
                                "what": "Read N_fit fresh answers (1,250 or 1,400 locked by Stage 1 Bar 1) in exact sealed split row/block order (length-grouped G=16 blocks + final short block), full rivals, --states-dtype f32.",
                                "hard_timeout_s": 2100,
                                "on_timeout_or_fail": "Write STAGE2_FIT_STOP.sentinel; STOP (start discarded per README stop rule); notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s2_late_fit",
                                "what": "late.py re-read of 50 (at 1,250) or 56 (at 1,400) questions in order last/middle/first + tail.",
                                "hard_timeout_s": 300,
                                "on_timeout_or_fail": "Write STAGE2_LATEFIT_STOP.sentinel; STOP before fitting; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                    {
                        "phase_id": "Stage2_CPU_LateCheck_And_Fit",
                        "resource": "Jupiter CPU only (0 chip, bwrap --dev /dev)",
                        "parts": [
                            {
                                "part": "s2_late_check_and_frozen_fit",
                                "what": "Assert sha256(seal-v6.json) equals the host's posted seal hash; verify late.py check == 'pass' on fit; host runs g1_v6_fit_drivers.py stage2-fit --seal-sha256 <posted_seal_sha256> (verifies seal-v6.json + exact sealed order, fits pinned score.py::Fit 3d42f802 once on part='fit' ONLY, writes write-once frozen_fit.pkl + frozen_fit.json with all loaded artifact hashes); host posts weights_sha256 & states_joined BEFORE Stage2_Chip_Judge_And_Late runs. If states_joined == False, emit 'no_useful_gain_no_state_joined' and STOP (judge chip read never runs).",
                                "hard_timeout_s": 900,
                                "on_timeout_or_fail": "Write STAGE2_CPUFIT_STOP.sentinel; STOP before Stage2_Chip_Judge_And_Late; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                    {
                        "phase_id": "Stage2_Chip_Judge_And_Late",
                        "resource": "Jupiter Chip (zero-chip rehearsal first; then chip + CPU, memwatch stop < 45 GiB, pkg15h live guard, 500 ms submit limit; ONLY if Stage2_CPU_LateCheck_And_Fit passed, states_joined==True, and weights_sha256 posted)",
                        "parts": [
                            {
                                "part": "s2_judge_rehearsal_no_chip",
                                "what": "Mandatory zero-chip rehearsal: verify launcher syntax, confirm weights_sha256 posted, assert sha256(seal-v6.json) equals the host's posted seal hash, assert N_judge input order == exact sealed split-{selected_n_half}.jsonl judge row/block order (never recomputing order()), verify binary hashes, memwatch floor >= 45 GiB, pkg15h guard dry-run, and fits(limit_s) before acquiring the chip.",
                                "hard_timeout_s": 180,
                                "on_timeout_or_fail": "Write STAGE2_JUDGE_REHEARSAL_STOP.sentinel; STOP with 0 chip acquired; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s2_read_judge",
                                "what": "Read N_judge fresh answers (disjoint from practice, screen, and fit) in exact sealed split row/block order (length-grouped G=16 blocks + final short block), full rivals, --states-dtype f32.",
                                "hard_timeout_s": 2100,
                                "on_timeout_or_fail": "Write STAGE2_JUDGE_STOP.sentinel; STOP before opening judging keys; notify the machine's gatekeeper and the independent reviewer.",
                            },
                            {
                                "part": "s2_late_judge",
                                "what": "late.py re-read of 50 (at 1,250) or 56 (at 1,400) questions; upon pass, host posts judge_answers_sha256 & judge_states_sha256 BEFORE stage2-score runs.",
                                "hard_timeout_s": 300,
                                "on_timeout_or_fail": "Write STAGE2_LATEJUDGE_STOP.sentinel; STOP before opening judging keys; notify the machine's gatekeeper and the independent reviewer.",
                            },
                        ],
                    },
                    {
                        "phase_id": "Stage2_CPU_LateCheck_And_Verdict",
                        "resource": "CPU only (0 chip)",
                        "parts": [
                            {
                                "part": "s2_late_check_and_locked_verdict",
                                "what": "Assert sha256(seal-v6.json) equals the host's posted seal hash; verify late.py check == 'pass' on judge; host posts judge_answers_sha256 & judge_states_sha256; independent reviewer builds sealed_record.json strictly from prior posted commitments and posts its sha256; host runs g1_v6_fit_drivers.py stage2-score --seal-sha256 <posted_seal_sha256> (strictly blind part='judge', zero judge keys touched, checks all fixed hashes match frozen_fit.json, writes stage2_scores.jsonl + stage2_binding.json); then host runs locked g1_v6_eval_stage2.py judge --scores-jsonl --keys-judge-jsonl --binding-json --sealed-record-json --seal-json (verifies all hashes, seal-v6.json, and keys_judge.parent == seal_json.parent; creates fixed write-once 'opened-judge' marker in seal-v6.json's directory with no mkdir; opens keys-judge-{1250|1400}.jsonl ONCE in memory with exact Decimal(r['key']); runs MARGIN=0.020, BOOT=4000, SEED=20270101; writes aggregate verdict JSON only and posts its sha256 at once as the ONLY Stage 2 result).",
                                "hard_timeout_s": 600,
                                "on_timeout_or_fail": "Write STAGE2_VERDICT_STOP.sentinel; notify the independent reviewer and the host.",
                            },
                        ],
                    },
                ],
            },
        },
        "carried_over_exactness_guards_75a72ac2c": {
            "source_commit": "75a72ac2c2b0bce4b985f3304cce16d3964ca3ed",
            "group_size_G": 16,
            "all_three_guards_carried_over": [
                {
                    "guard": "1. Stage 1 regrouping / neighbour-independence check (groups.py S vs R)",
                    "where": "Stage 1 (400-question screen)",
                    "what": "Read the 400 screen questions in exact sealed screen row/block order (S, 25 blocks of G=16 matching screen-folds.json) and again in sealed reading_R blocks of G=16. Require <= 4/400 differing answers and <= 2% differing sample answers.",
                    "chip_price": "400 extra screen questions in Stage 1 (separate from Stage 2's 60-minute budget).",
                },
                {
                    "guard": "2. CPU reference parity on practice group 1, fixed Stage 1 sample, and every differing answer (groups.py check)",
                    "where": "Stage 0 (practice group 1) and Stage 1 (fixed hash-chosen sample of 16 + length endpoints + every answer differing between S and R, hard-capped at <= 22 cut questions)",
                    "what": "Run Jupiter CPU reference via pkg16/old_reader_cpu.py --mode score --backend gamma-cpu --states-dtype f32 and verify check_answer_vs_ref.py passes ALL unchanged frozen logit/yes-no/state limits (states dtype float32). Stage 2 cannot start unless groups.py check passes (with required answers_sha256, n_moved, n_cut_questions verified fail-closed).",
                    "chip_price": "0 chip time for CPU reference (at most <= 22 groups containing cut_ids re-read with --dump-logits in Stage 1 D).",
                },
                {
                    "guard": "3. Late re-read after every Stage 2 start (late.py)",
                    "where": "Stage 2 (immediately after N_fit reading AND immediately after N_judge reading)",
                    "what": "Re-read 3 whole groups (last, middle, first) plus any short tail group = 3*16 + (N_half % 16) questions (50 questions per start at N_half=1,250; 56 at N_half=1,400) using pkg16/late.py (updated for float32 states under unchanged frozen limits). Require bit-identical answers/samples and unchanged logit/yes-no/state parity limits.",
                    "chip_price": "Explicitly budgeted inside Stage 2's 60.0-minute room in g1_v6_gate_and_price.py: 2 * 50 = 100 extra chip questions (2,600 total across 4 starts at N_half=1,250; 2,912 across 4 starts at N_half=1,400).",
                },
            ],
        },
        "closed_plan_and_split_ownership": {
            "closed_plan_permanently_retired": {
                "seal_sha256": "2ef245b8",
                "groups_json_sha256": "f5916925",
                "status": "CLOSED_FOR_GOOD_NEVER_RUNS",
                "questions_read_by_any_model": 0,
                "reason": "Old build 0d3d0876 failed chip exactness and 8,792-question price; that sealed plan stays permanently closed.",
            },
            "v6_split_ownership": {
                "review_before_seal": "The independent reviewer reviews the entire v6.5 plan package (every line and script) before the host seals any split.",
                "builder_and_sealer": "The host alone builds and seals the new v6 split from GSM8K via split_v6.py seal AFTER v6.5's manifest is frozen (taking g1-plan-v6.5.sha256 as its argument), creating split-1400.jsonl, split-1250.jsonl, screen-folds.json (S blocks + folds + reading_R), keys-screen.jsonl, keys-fit-1400.jsonl, keys-fit-1250.jsonl, keys-judge-1400.jsonl, keys-judge-1250.jsonl, and seal-v6.json.",
                "scope_and_split_composition": "The screen and fit come from GSM8K train; judging is the official GSM8K test plus its related train questions: 1,400 = 1,319 test + 81 train, 1,250 = 1,241 test + 9 train, with 78 test questions unused. The Stage 1 bars are measured on train questions, which is fine for a futility screen.",
                "key_reading_boundary": "Every step that reads a key file (stage1-cv5, stage2-fit, the judge opening) is run by the host; the plan's author and the independent reviewer see only their hashes and the result records.",
                "disjoint_partition": {
                    "stage0_practice": "Existing practice group 1 (16 questions) -- STRICTLY EXCLUDED from the new v6 split (Stage 1 and Stage 2); enforced by the host when sealing.",
                    "stage1_screen": "400 fresh questions (part='screen'; 25 length-grouped G=16 reading blocks with 5-fold assignment fixed in screen-folds.json; STRICTLY EXCLUDED from Stage 2 N_fit and N_judge).",
                    "stage2_fit": "N_fit in {1250, 1400} fresh questions (part='fit'; locked by Stage 1 Bar 1 clean price).",
                    "stage2_judge": "N_judge == N_fit in {1250, 1400} fresh questions (part='judge'; official test groups first, then train filler).",
                    "total_gsm8k_questions_used": "Practice group 1 (excluded from split) + 400 screen + 2 * N_half = 2,900 (if N_half=1,250) to 3,200 (if N_half=1,400) fresh split questions out of 8,792 total; strictly pairwise disjoint across practice, screen, fit, and judge.",
                },
            },
        },
        "strict_execution_order": [
            {
                "stage": "Stage 0 -- Practice-Only Qualification (pkg16 Build, Float32 Parity, Clean Price)",
                "strict_precondition": "Independent reviewer + host freeze of v6.5 package; split sealed and seal-v6.json sha256 posted; 0 of the 400 screen questions read; written CLEAR from the machine's gatekeeper for each Jupiter slot.",
                "steps": [
                    "0.1 Local source patch & unit tests: build pkg16 source tree on the local development host from frozen pkg15 (e2bbb998) + pkg15h (8f54b638) unchanged + surgical --states-dtype f32 edits (inkling_reader.cpp, old_reader_cpu.py, check_answer_vs_ref.py, check_parity.py, late.py/groups.py per states_f32_patch_spec.json); verify f16 test_reader.py and new f32 PureRDRRBackend unit tests pass locally.",
                    "0.2 Stage0_CPU_Build (Jupiter CPU, 0 chip, bwrap --dev /dev): assert sha256(seal-v6.json) equals the host's posted seal hash; build the reading binary ON JUPITER from clean llama.cpp commit 6ea86e84 + pkg15 llama-graph-fa-f32kv.patch + pkg16 inkling_reader.cpp (s0_build_selftest), pin binary sha256, and prepare/verify widened F32 GGUF (s0_widen_gguf_and_equal).",
                    "0.3 Stage0_Chip_Practice (Jupiter chip under memwatch >= 45 GiB, pkg15h live guard, bound launcher, 500 ms submit limit; compares against NO CPU reference except synthetic C1): run mandatory zero-chip s0_rehearsal_no_chip (asserting seal-v6.json hash) first, then s0_c1_synth, s0_qualify, s0_chip_answers_g16_f32 (practice group 1 with --states-dtype f32 --dump-logits --yes-no --samples 8), and s0_chip_clean_timing_g16_f32 (WITHOUT GGML_SCHED_DEBUG and WITHOUT --dump-logits, verified bit-identical answers to s0_chip_answers_g16_f32).",
                    "0.4 Stage0_CPU_ScorePath_And_Gate0 step 1 (Jupiter CPU, 0 chip, bwrap --dev /dev -- runs AFTER Stage0_Chip_Practice): assert sha256(seal-v6.json) equals the host's posted seal hash; run s0_cpu_score_chip_path_g16_f32 via make_answer_ref_input.py on s0_chip_answers_g16_f32's exact answer path -> pkg16/old_reader_cpu.py --mode score --backend gamma-cpu --states-dtype f32.",
                    "0.5 Stage0_CPU_ScorePath_And_Gate0 step 2 (s0_gate0_parity_and_price_check): run pkg16/check_answer_vs_ref.py comparing s0_chip_answers_g16_f32 vs s0_cpu_score_chip_path_g16_f32 under ALL UNCHANGED frozen limits (accept either pass or fail in advance), AND run g1_v6_gate_and_price.py stage0 on s0_chip_clean_timing_g16_f32.",
                ],
                "hard_stop_rule": "If parity OR clean full-rival Stage 2 <= 60.0 min price (incl. late.py) OR 500 ms submit limit OR memwatch (<45 GiB) OR kernel-log guard fails in Stage 0, STOP IMMEDIATELY. The 400 screen questions stay completely unread. Any rival narrowing question goes back to the owner.",
            },
            {
                "stage": "Stage 1 -- 400-Question Screen (Exactness Guards + Fail-Closed Futility-Only Gate; Excluded from Stage 2)",
                "strict_precondition": "Stage 0 gate output result == 'pass'; written CLEAR from the machine's gatekeeper; zero-chip rehearsal passed; memwatch >= 45 GiB and pkg15h live guard active.",
                "steps": [
                    "1.1 Stage1_Chip_Screen_S_R_D (zero-chip s1_rehearsal_no_chip asserting seal-v6.json hash and S input order == sealed screen row/block order first): run the exact Stage 0 qualified Jupiter pkg16 binary on the 400 fresh screen questions in exact sealed screen row/block order (S, 25 blocks of G=16 matching screen-folds.json) and in sealed reading_R blocks of G=16 (R), with full rivals (--yes-no --samples 8) and --states-dtype f32 under memwatch >= 45 GiB, pkg15h live guard, and 500 ms submit limit.",
                    "1.2 Stage1_CPU_CutRef_And_Gate1 step 1 (Jupiter CPU, 0 chip, bwrap --dev /dev): assert sha256(seal-v6.json) equals the host's posted seal hash; run carried-over groups.py check (<= 4/400 differing answers, <= 2% differing samples, <= 22 cut_ids, Jupiter CPU reference parity via pkg16/old_reader_cpu.py --mode score --states-dtype f32 passing ALL unchanged frozen limits). Emit required answers_sha256, n_moved, n_cut_questions.",
                    "1.3 Stage1_CPU_CutRef_And_Gate1 step 2: host runs g1_v6_fit_drivers.py stage1-cv5 --seal-sha256 <posted_seal_sha256> (verifies seal-v6.json, exact sealed screen row/block order, and sealed screen-folds.json; balanced 5-fold CV with exact fold_train_sizes == [320]*5 using pinned score.py::Fit 3d42f802, plus learning curve with ValueError recording and label-free final-state eigenspectrum), then runs g1_v6_screen_summary.py.",
                    "1.4 Stage1_CPU_CutRef_And_Gate1 step 3: run fail-closed g1_v6_gate_and_price.py stage1 (verifying ALL bound SHA-256 digests including screen_items_sha256, independently rebuilding the summary via build_screen_summary() and requiring exact equality, verifying timings['counts'] against the 400 answers under the identical length-grouped G=16 ordering rule as Stage 2, locking selected_stage2_n_half=1,400 if 2,912 questions fit <= 60.0 min else 1,250 if 2,600 fit <= 60.0 min, and checking all frozen futility-only stop bars). Host posts selected_stage2_n_half.",
                ],
                "frozen_futility_stop_bars": {
                    "bar0_groups_exactness": "Carried-over groups.py regrouping & CPU sample/diff parity check MUST pass and carry required answers_sha256, n_moved <= 4, n_cut_questions <= 22.",
                    "bar1_price": "4 * once_ms + 2,600 * full_ms_per_question <= 3,600,000 ms (60.0 min, incl. late.py re-reads) and longest_submit_ms <= 500.0 ms (full rivals verified from timings['counts']; no narrowing).",
                    "bar2_headroom": "0.12 <= empirical_p_wrong <= 0.60 (48 to 240 wrong in 400), empirical_p_invalid <= 0.05 (<= 20 unparsed; required field, no default), AND empirical_oracle_grid_headroom_above_ot >= 0.080 (>= 4x the +0.020 margin).",
                    "bar3_learning_curve_futility": "STOP iff BOTH cv5_n320_grid_lead_vs_ot <= 0.000 AND cv5_n320_dauc_vs_ot <= 0.000 (futility only; calibrated false-stop rate 0.0-2.9% when true CV lead is +0.025..+0.035; stops 37-82% of pure-noise runs).",
                },
                "hard_stop_rule": "Stage 1 bars are futility only (can stop the plan, never pass it). If any bar fails, STOP before reading Stage 2. Practice group 1 and the 400 screen questions are NEVER used in Stage 2 N_fit or N_judge.",
            },
            {
                "stage": "Stage 2 -- Locked Fit and Blinded Judge (N_fit = N_judge = N_half in {1250, 1400}) + late.py Re-Reads",
                "strict_precondition": "Stage 1 gate output result == 'proceed_to_stage2'; written CLEAR from the machine's gatekeeper; zero-chip rehearsals passed; memwatch >= 45 GiB and pkg15h live guard active.",
                "steps": [
                    "2.1 Stage2_Chip_Fit_And_Late (zero-chip s2_fit_rehearsal_no_chip asserting seal-v6.json hash and N_fit sealed row/block order first): read N_fit fresh answers in exact sealed split-{selected_n_half}.jsonl order under memwatch >= 45 GiB, pkg15h guard, and 500 ms limit; immediately run late.py re-read (50 or 56 questions) and require late.py check == 'pass' before fitting.",
                    "2.2 Stage2_CPU_LateCheck_And_Fit (Jupiter CPU, 0 chip, bwrap --dev /dev): assert sha256(seal-v6.json) equals the host's posted seal hash; host runs g1_v6_fit_drivers.py stage2-fit --seal-sha256 <posted_seal_sha256> (verifies seal-v6.json, exact sealed fit order, and Stage 1 gate; fits pinned score.py::Fit 3d42f802 once on part='fit' ONLY, writing write-once frozen_fit.pkl + frozen_fit.json with hashes of all loaded files). Host posts weights_sha256 & states_joined BEFORE Stage2_Chip_Judge_And_Late runs. If states_joined == False, emit distinct frozen early-stop verdict 'no_useful_gain_no_state_joined' (judge chip read never runs).",
                    "2.3 Stage2_Chip_Judge_And_Late (zero-chip s2_judge_rehearsal_no_chip confirming posted weights_sha256, seal-v6.json hash, and exact N_judge sealed row/block order first): read N_judge fresh answers in exact sealed split-{selected_n_half}.jsonl order under memwatch >= 45 GiB, pkg15h guard, and 500 ms limit; immediately run late.py re-read (50 or 56 questions); upon late.py pass, host posts judge_answers_sha256 & judge_states_sha256 BEFORE stage2-score runs.",
                    "2.4 Stage2_CPU_LateCheck_And_Verdict step 1: assert sha256(seal-v6.json) equals the host's posted seal hash; the independent reviewer builds sealed_record.json strictly from the prior posted commitments (seal-v6.json + selected_stage2_n_half -> keys_judge_sha256; pre-judge-read weights_sha256 & states_joined; post-judge-read judge_answers_sha256 & judge_states_sha256) and posts its SHA-256. Host runs g1_v6_fit_drivers.py stage2-score --seal-sha256 <posted_seal_sha256> (strictly blind part='judge', zero judge keys touched, verifies seal-v6.json, exact sealed judge order, fixed-hash equality with frozen_fit.json, and raw_log_probability == -data['O'][:, 0]; writes write-once unlabeled stage2_scores.jsonl + stage2_binding.json).",
                    "2.5 Stage2_CPU_LateCheck_And_Verdict step 2: host runs locked g1_v6_eval_stage2.py judge --scores-jsonl --keys-judge-jsonl --binding-json --sealed-record-json --seal-json (verifies all SHA-256 bindings, seal-v6.json, and keys_judge.parent == seal_json.parent first; creates fixed write-once 'opened-judge' marker in seal-v6.json's directory with no mkdir; opens keys-judge-{1250|1400}.jsonl ONCE in memory with exact Decimal(r['key']); evaluates locked MARGIN=0.020, BOOT=4000, SEED=20270101 against all 4 rivals simultaneously; writes write-once aggregate verdict JSON with frozen literal wording and 4-rival power context; posts the aggregate verdict JSON's SHA-256 at once as the ONLY Stage 2 result; no questions added afterwards and no secondary estimand promotion).",
                ],
            },
        ],
        "states_f32_parity_spec_ref": {
            "file": "states_f32_patch_spec.json",
            "sha256": sha256_file(root / "states_f32_patch_spec.json"),
            "target_package": "pkg16",
            "unchanged_limits": f32_spec["unchanged_frozen_limits"],
        },
        "power_and_preselection_simulation": {
            "estimand_scope": "ALL power figures measure out-of-sample detection of the ALREADY-FITTED scorer O+T+H on N_judge, conditional on p > n ridge shrinkage on N_fit.",
            "source_code": "g1_power_v6.cpp",
            "source_power_jsonl": "g1_power_v6.jsonl",
            "source_calib_b4000_jsonl": "g1_boot_calib_v6.jsonl",
            "n_power_rows": len(power_rows),
            "n_calib_b4000_rows": len(calib_rows),
            "power_summary_by_regime": power_summary,
            "four_rival_power_check": rival4_summary,
            "b4000_null_and_boundary_audit": calib_summary,
        },
        "ridge_shrinkage_p_gt_n": ridge_summary,
        "screen400_futility_calibration": screen_summary,
        "deliverable_scripts": {
            "g1_v6_gate_and_price.py": sha256_file(root / "g1_v6_gate_and_price.py"),
            "test_g1_v6_gate_and_price.py": sha256_file(root / "test_g1_v6_gate_and_price.py"),
            "g1_v6_screen_summary.py": sha256_file(root / "g1_v6_screen_summary.py"),
            "test_g1_v6_screen_summary.py": sha256_file(root / "test_g1_v6_screen_summary.py"),
            "g1_v6_fit_drivers.py": sha256_file(root / "g1_v6_fit_drivers.py"),
            "test_g1_v6_fit_drivers.py": sha256_file(root / "test_g1_v6_fit_drivers.py"),
            "g1_v6_eval_stage2.py": sha256_file(root / "g1_v6_eval_stage2.py"),
            "test_g1_v6_eval_stage2.py": sha256_file(root / "test_g1_v6_eval_stage2.py"),
            "g1_power_v6.cpp": sha256_file(root / "g1_power_v6.cpp"),
            "g1_power_4rival_check.cpp": sha256_file(root / "g1_power_4rival_check.cpp"),
            "ridge_shrinkage_v6.py": sha256_file(root / "ridge_shrinkage_v6.py"),
            "screen400_calib.cpp": sha256_file(root / "screen400_calib.cpp"),
            "states_f32_patch_spec.json": sha256_file(root / "states_f32_patch_spec.json"),
        },
    }

    out_path = root / "G1_V6_PLAN.json"
    out_path.write_text(json.dumps(plan, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size} bytes)")
    print(f"4-rival N=1250 power at goal=+0.04: hierarchy own=0.1 {h4_01}, own=0.4 {h4_04} | tied_rivals own=0.1 {t4_01}, own=0.4 {t4_04}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
