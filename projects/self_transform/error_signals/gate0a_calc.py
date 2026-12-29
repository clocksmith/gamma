#!/usr/bin/env python3
"""Reproducible zero-dependency Gate 0A feasibility, timing, and review-budget calculator.

Strictly read-only (no model runs, no network fetches, no leases).
When placed in `projects/self_transform/error_signals/`, defaults to reading
`../lora_function/evidence/gpu-answers.jsonl` relative to `__file__`, or accepts
`--gpu-answers PATH` when run from a staging folder.

Computes:
1. GPU parity breach record (`taught-back-stock-taught` `long-2`, limit 0.05 intact) and
   separated untaped (`ran`) vs taped (`taped`) timings from `gpu-answers.jsonl`.
2. Direct review-budget sensitivity (no "exact N from AUC"):
   - Policy P1: Independent 4-answer blocks, testing H0 (zero gain) against one fixed rival
     via exact one-sided McNemar binomial sign test at alpha=0.05, plus exact probability of
     reaching a minimum-effect floor before significance and cluster DEFF inflation.
   - Policy P2: Global top-K review using BOTH distinct overlap counts:
     total review-set overlap O_set = |R_new cap R_ord| in [O_err, K] and
     shared error catches O_err = |R_new cap R_ord cap E| in [0, B],
     giving net extra catches <= min(E - B, K - O_set) - (B - O_err).
3. Full-lifecycle cost ledgers (cleared CPU vs hypothetical-if-cleared GPU) with per-split
   model load accounting (3x load across 3 disjoint train/screen/confirmation splits).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

DEFAULT_GPU_ANSWERS = Path(__file__).resolve().parent.parent / "lora_function/evidence/gpu-answers.jsonl"
GAMMA_PIN = "609d3f70bfee7d5cf8aaf35ff1c150c7fcaed883"
GPU_ANSWERS_SHA256 = "008ff38a9feb81917a31e65ad9b9f9cb05d0756e5b6ca457dbd543682ccb7d2c"

# Pinned constants from Gamma 609d3f70bfee7d5cf8aaf35ff1c150c7fcaed883
PARITY_LIMIT = 0.05  # lora_function/device_check.py LIMIT (must NOT be lowered)
CPU_LOAD_SEC = 150.0  # 2.5 min measured in closed_thoughts/PLAN.md & NOT_RUN.md
GPU_LOAD_EST_SEC = 150.0  # Unmeasured separately in gpu-answers.jsonl; floor >= CPU load
STATE_BYTES_PER_ANSWER_RECORD = 4 * 4 * 2304 * 2  # record.py: 4 sites x 4 pools x 2304 x f16 = 73,728 B
TAPE_BYTES_PER_TOKEN = 2304 * 2  # full per-token f16 state vector = 4,608 B/tok
LANE_KV_BYTES_PER_POS = 393_216  # record.py LANE = 393,216 B/pos/lane

# Measured CPU throughput rates from Gamma 609d3f70b:
# error_signals/RESULT.md: 37,203 written + 21,581 read-alone + 27,991 Yes/No = 86,775 per-item steps
# plus 43,795 shared-opening tokens in 4.4 h (15,840 s) on 12 CPU lanes.
SQL_MEASURED_STEPS = 37_203 + 21_581 + 27_991  # 86,775 steps
SQL_SHARED_READ_TOKS = 43_795
CPU_READ_SEC_PER_TOK = 0.0471  # house_rules/G1-SCREEN.md / closed_thoughts/PLAN.md
CPU_SQL_NET_SEC_PER_STEP = (4.4 * 3600.0 - CPU_LOAD_SEC - SQL_SHARED_READ_TOKS * CPU_READ_SEC_PER_TOK) / SQL_MEASURED_STEPS  # 0.1570 s/step
# small_changes/FROZEN.md: 1h 44m 2s (6,242 s) for 10 requests with thought, loading & checks included.
CPU_REAL_CODE_SEC_PER_REQ_EXCL_LOAD = (6242.0 - CPU_LOAD_SEC) / 10.0  # 609.2 s/req (10.15 min/req)
CPU_MBPP_AUDIT_SEC_PER_REQ = (5.4 * 3600.0) / 200.0  # error_signals/AUDIT.md: 5.4 h / 200 answers = 97.2 s/req (before load/replay/mark)


def parse_gpu_answers(path: Path) -> dict[str, Any]:
    """Verify exact SHA-256 of gpu-answers.jsonl (fail closed) and extract parity & timing rows."""
    raw = path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != GPU_ANSWERS_SHA256:
        raise ValueError(
            f"gpu-answers.jsonl SHA-256 mismatch: got {actual_sha}, expected {GPU_ANSWERS_SHA256} (Gamma pin {GAMMA_PIN})"
        )
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    breaches = []
    timings = []
    for r in rows:
        part = r.get("part", "")
        what = r.get("what", "")
        if part == "taught-back-stock-taught" and r.get("ok") is False:
            breaches.append(r)
        if "seconds" in r and (what.startswith("ran ") or what.startswith("taped ")):
            timings.append({
                "part": part,
                "what": what,
                "mode": "untaped_ran" if what.startswith("ran ") else "taped",
                "backend": "cpu" if "-cpu-" in part else "gpu",
                "seconds": r["seconds"],
                "steps": r.get("steps"),
                "asked": r.get("asked"),
                "once": r.get("once"),
                "tokens": r.get("tokens"),
                "longest": r.get("longest"),
            })

    def find_t(part: str, prefix: str) -> dict[str, Any]:
        for t in timings:
            if t["part"] == part and t["what"].startswith(prefix):
                return t
        raise KeyError((part, prefix))

    pairs_overhead = [
        ("lora-wide-12 (12 lanes)", find_t("again-free-lora-wide", "ran lora-wide-12,"), find_t("again-free-lora-wide", "taped lora-wide-12-watched,")),
        ("lora-wide-4 (4 lanes)", find_t("again-free-lora-wide", "ran lora-wide-4,"), find_t("again-free-lora-wide", "taped lora-wide-4-watched,")),
        ("stock-shown-4 (4 lanes)", find_t("few4-free-stock-shown", "ran stock-shown-4,"), find_t("few4-free-stock-shown", "taped stock-shown-4-watched,")),
        ("stock-shown-3 (3 lanes)", find_t("few4-free-stock-shown", "ran stock-shown-3,"), find_t("few4-free-stock-shown", "taped stock-shown-3-watched,")),
        ("lora-far-3 (3 lanes)", find_t("run4-free-lora-far", "ran lora-far-3,"), find_t("run4-free-lora-far", "taped lora-far-3-watched,")),
        ("stock-far-3 (3 lanes)", find_t("run4-free-stock-far", "ran stock-far-3,"), find_t("run4-free-stock-far", "taped stock-far-3-watched,")),
        ("stock-taught-3 (3 lanes)", find_t("taught-free-stock-taught", "ran stock-taught-3,"), find_t("taught-free-stock-taught", "taped stock-taught-3-watched,")),
    ]
    overhead_summary = []
    for label, ran_r, tap_r in pairs_overhead:
        pct = 100.0 * (tap_r["seconds"] - ran_r["seconds"]) / ran_r["seconds"]
        per_step_ran = ran_r["seconds"] / (ran_r["steps"] + ran_r["asked"]) if ran_r["steps"] else None
        overhead_summary.append({
            "label": label,
            "ran_sec": ran_r["seconds"],
            "taped_sec": tap_r["seconds"],
            "tape_overhead_pct": round(pct, 2),
            "steps": ran_r["steps"],
            "asked": ran_r["asked"],
            "once": ran_r["once"],
            "ran_sec_per_step_plus_asked": round(per_step_ran, 4) if per_step_ran else None,
        })

    cpu_gpu_speedups = [
        ("stock-shown (few4 matched, 4 lanes, 2,985 tok, 8 Qs)", find_t("few4-cpu-stock", "taped stock-shown,"), find_t("few4-free-stock-shown", "ran stock-shown-4,"), find_t("few4-free-stock-shown", "taped stock-shown-4-watched,")),
        ("stock-taught (3 lanes, long opening + thought, 3 Qs)", find_t("taught-cpu-stock", "taped stock-taught,"), find_t("taught-free-stock-taught", "ran stock-taught-3,"), find_t("taught-free-stock-taught", "taped stock-taught-3-watched,")),
        ("lora-far (3 lanes, high-effort window 4641, 3 Qs)", find_t("run4-cpu-lora", "taped lora-far,"), find_t("run4-free-lora-far", "ran lora-far-3,"), find_t("run4-free-lora-far", "taped lora-far-3-watched,")),
        ("stock-far (3 lanes, high-effort thought 4450 tok, 3 Qs)", find_t("run4-cpu-stock", "taped stock-far,"), find_t("run4-free-stock-far", "ran stock-far-3,"), find_t("run4-free-stock-far", "taped stock-far-3-watched,")),
    ]
    speedup_summary = []
    for label, cpu_r, gpu_ran, gpu_tap in cpu_gpu_speedups:
        speedup_summary.append({
            "label": label,
            "cpu_taped_sec": cpu_r["seconds"],
            "gpu_ran_sec": gpu_ran["seconds"],
            "gpu_taped_sec": gpu_tap["seconds"],
            "speedup_taped_vs_taped": round(cpu_r["seconds"] / gpu_tap["seconds"], 2),
            "speedup_cpu_taped_vs_gpu_ran": round(cpu_r["seconds"] / gpu_ran["seconds"], 2),
        })

    return {
        "gpu_answers_sha256": actual_sha,
        "parity_breaches": breaches,
        "overhead_summary": overhead_summary,
        "speedup_summary": speedup_summary,
        "gpu_12lane_ran_sec_per_step": round(129.8 / (1943 + 277), 5),
        "gpu_12lane_taped_sec_per_step": round(139.3 / (1943 + 277), 5),
    }


def _binom_pmf(n: int, k: int, p: float) -> float:
    if k < 0 or k > n:
        return 0.0
    if p == 0.0:
        return 1.0 if k == 0 else 0.0
    if p == 1.0:
        return 1.0 if k == n else 0.0
    return math.exp(
        math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
        + k * math.log(p) + (n - k) * math.log(1.0 - p)
    )


def _binom_sf(n: int, k_min: int, p: float) -> float:
    if k_min <= 0:
        return 1.0
    if k_min > n:
        return 0.0
    return sum(_binom_pmf(n, k, p) for k in range(k_min, n + 1))


def exact_mcnemar_power(m_blocks: int, p10: float, p01: float, alpha: float = 0.05) -> float:
    """Exact one-sided McNemar sign-test power against H0: zero gain (one fixed rival)."""
    p_disc = p10 + p01
    if p_disc <= 0.0 or m_blocks <= 0:
        return 0.0
    q_alt = p10 / p_disc
    mean_d = m_blocks * p_disc
    sd_d = math.sqrt(m_blocks * p_disc * (1.0 - p_disc))
    lo = max(1, int(math.floor(mean_d - 7.0 * sd_d)))
    hi = min(m_blocks, int(math.ceil(mean_d + 7.0 * sd_d)))
    power = 0.0
    for d in range(lo, hi + 1):
        pd = _binom_pmf(m_blocks, d, p_disc)
        if pd < 1e-12:
            continue
        crit = d + 1
        tail = 0.0
        for k in range(d, -1, -1):
            tail += _binom_pmf(d, k, 0.5)
            if tail <= alpha + 1e-15:
                crit = k
            else:
                break
        if crit <= d:
            power += pd * _binom_sf(d, crit, q_alt)
    return power


def exact_prob_reach_floor(m_blocks: int, p10: float, p01: float, min_lead: int) -> float:
    """Exact P(N10 - N01 >= min_lead) before significance across `m_blocks` independent blocks."""
    p_disc = p10 + p01
    if min_lead <= 0:
        return 1.0
    if p_disc <= 0.0 or min_lead > m_blocks:
        return 0.0
    q_alt = p10 / p_disc
    mean_d = m_blocks * p_disc
    sd_d = math.sqrt(m_blocks * p_disc * (1.0 - p_disc))
    lo = max(min_lead, int(math.floor(mean_d - 7.0 * sd_d)))
    hi = min(m_blocks, int(math.ceil(mean_d + 7.0 * sd_d)))
    prob = 0.0
    for d in range(lo, hi + 1):
        pd = _binom_pmf(m_blocks, d, p_disc)
        if pd < 1e-12:
            continue
        # N10 - N01 = 2*N10 - d >= min_lead  <=>  N10 >= ceil((d + min_lead) / 2)
        k_min = (d + min_lead + 1) // 2
        if k_min <= d:
            prob += pd * _binom_sf(d, k_min, q_alt)
    return prob


def min_blocks_for_mcnemar_power(p10: float, p01: float, target_power: float = 0.80, alpha: float = 0.05) -> int | None:
    if p10 <= p01:
        return None
    lo, hi = 10, 50
    while hi <= 5000 and exact_mcnemar_power(hi, p10, p01, alpha) < target_power:
        lo = hi
        hi *= 2
    if hi > 5000:
        if exact_mcnemar_power(5000, p10, p01, alpha) < target_power:
            return None
        hi = 5000
    while lo < hi:
        mid = (lo + hi) // 2
        if exact_mcnemar_power(mid, p10, p01, alpha) >= target_power:
            hi = mid
        else:
            lo = mid + 1
    return lo


def mcnemar_sensitivity_grid() -> dict[str, Any]:
    """Illustrative Policy P1 scenarios (testing H0: zero gain against one fixed rival)."""
    scenarios = [
        ("Illustrative +2% of K (p10=0.07, p01=0.05)", 0.07, 0.05),
        ("Illustrative +3% of K (p10=0.08, p01=0.05)", 0.08, 0.05),
        ("Illustrative +4% of K (p10=0.09, p01=0.05)", 0.09, 0.05),
        ("Illustrative +5% of K (p10=0.10, p01=0.05)", 0.10, 0.05),
        ("AUDIT.md coding low +10% of K (p10=0.20, p01=0.10)", 0.20, 0.10),
        ("Illustrative +10% of K (p10=0.15, p01=0.05)", 0.15, 0.05),
        ("AUDIT.md coding high +20% of K (p10=0.25, p01=0.05)", 0.25, 0.05),
    ]
    rows = []
    for label, p10, p01 in scenarios:
        p_m50 = exact_mcnemar_power(50, p10, p01)
        p_m100 = exact_mcnemar_power(100, p10, p01)
        p_m200 = exact_mcnemar_power(200, p10, p01)
        m80 = min_blocks_for_mcnemar_power(p10, p01, 0.80)
        n80_indep = m80 * 4 if m80 else None
        rows.append({
            "scenario": label,
            "p10": p10,
            "p01": p01,
            "net_delta_pct_of_K": round(100.0 * (p10 - p01), 1),
            "power_zero_N200_K50": round(p_m50, 5),
            "power_zero_N400_K100": round(p_m100, 5),
            "power_zero_N800_K200": round(p_m200, 5),
            "blocks_for_80pct_vs_zero": m80,
            "N_for_80pct_indep": n80_indep,
            "N_for_80pct_DEFF1p5": round(n80_indep * 1.5) if n80_indep else None,
            "N_for_80pct_DEFF2p5": round(n80_indep * 2.5) if n80_indep else None,
        })

    # Explicit null-vs-floor check for p10=0.08, p01=0.05
    floor_check = {
        "p10": 0.08,
        "p01": 0.05,
        "N3792_M948_power_vs_zero": round(exact_mcnemar_power(948, 0.08, 0.05), 5),
        "N3792_M948_prob_reach_4pctK_floor_38": round(exact_prob_reach_floor(948, 0.08, 0.05, math.ceil(0.04 * 948)), 5),
        "N3600_M900_power_vs_zero": round(exact_mcnemar_power(900, 0.08, 0.05), 5),
        "N3600_M900_prob_reach_4pctK_floor_36": round(exact_prob_reach_floor(900, 0.08, 0.05, math.ceil(0.04 * 900)), 5),
    }
    return {"rows": rows, "zero_vs_floor_check": floor_check}


def global_topk_ceiling_grid() -> list[dict[str, Any]]:
    """Evaluate exact Policy P2 overlap ceiling with BOTH O_set and O_err.

    Let R_new, R_ord be the two top-K review sets (|R_new| = |R_ord| = K) and E_set the silent errors (|E_set| = E):
      - B = |R_ord cap E_set| (baseline catches)
      - O_err = |R_new cap R_ord cap E_set| in [0, B] (shared error catches)
      - O_set = |R_new cap R_ord| in [O_err, K] (total review-set overlap, incl. shared non-errors)
    Unique new catches U_new <= min(E - B, K - O_set).
    Net extra catches Delta_C = (O_err + U_new) - B <= min(E - B, K - O_set) - (B - O_err).
    """
    rows = []
    for n in (200, 400, 800):
        k = n // 4
        for prev in (0.20, 0.35):
            e = round(n * prev)
            for b_frac in (0.55, 0.70, 0.85):
                b = round(min(e, k) * b_frac)
                # Sweep both O_err <= B and O_set >= O_err (including O_set > B from shared non-errors)
                for o_err_frac in (1.0, 0.85, 0.70):
                    o_err = round(b * o_err_frac)
                    non_err_in_ord = k - b
                    for shared_non_err_frac in (0.0, 0.50, 0.80):
                        o_set = min(k, o_err + round(non_err_in_ord * shared_non_err_frac))
                        u_new_max = min(e - b, k - o_set)
                        net_lead_max = u_new_max - (b - o_err)
                        dc10 = math.ceil(0.10 * k)
                        dc4 = math.ceil(0.04 * k)
                        rows.append({
                            "N": n,
                            "K": k,
                            "prevalence": prev,
                            "E": e,
                            "B": b,
                            "O_err": o_err,
                            "O_set": o_set,
                            "u_new_ceiling_min_E_minus_B_and_K_minus_Oset": u_new_max,
                            "net_lead_ceiling": net_lead_max,
                            "clears_10pct_K": net_lead_max >= dc10,
                            "clears_4pct_K": net_lead_max >= dc4,
                        })
    return rows


def cost_ledgers(gpu_data: dict[str, Any]) -> dict[str, Any]:
    """Full-lifecycle cost ledgers with explicit per-split load, replay, and calibration accounting."""
    # Assumed (unmeasured) trivia workload: 55 per-item steps (~15 read_alone + ~14 decode + ~26 self-check ask).
    trivia_assumed_steps_per_q = 55
    trivia_cpu_sec_per_q = trivia_assumed_steps_per_q * CPU_SQL_NET_SEC_PER_STEP
    trivia_gpu_taped_sec_per_q = trivia_assumed_steps_per_q * gpu_data["gpu_12lane_taped_sec_per_step"]
    trivia_gpu_plus20_sec_per_q = trivia_gpu_taped_sec_per_q * 1.20

    def trivia_stage(n_q: int, *, splits: int = 1, replay_per_split: int = 16) -> dict[str, Any]:
        load_cpu_s = splits * CPU_LOAD_SEC
        load_gpu_s = splits * GPU_LOAD_EST_SEC
        replay_cpu_s = splits * replay_per_split * 80 * CPU_READ_SEC_PER_TOK
        replay_gpu_s = replay_cpu_s / 2.62
        cal_mark_s = splits * 60.0
        cpu_total_min = (load_cpu_s + n_q * trivia_cpu_sec_per_q + replay_cpu_s + cal_mark_s) / 60.0
        gpu_opt_min = (load_gpu_s + n_q * trivia_gpu_taped_sec_per_q + replay_gpu_s + cal_mark_s) / 60.0
        gpu_cons_min = (load_gpu_s + n_q * trivia_gpu_plus20_sec_per_q + replay_gpu_s + cal_mark_s) / 60.0
        storage_mb = (n_q * STATE_BYTES_PER_ANSWER_RECORD) / (1024.0 * 1024.0)
        return {
            "N": n_q,
            "splits_loaded": splits,
            "assumed_steps_per_q": trivia_assumed_steps_per_q,
            "cpu_total_min": round(cpu_total_min, 1),
            "gpu_hypothetical_opt_min": round(gpu_opt_min, 1),
            "gpu_hypothetical_plus20pct_min": round(gpu_cons_min, 1),
            "states_storage_mb": round(storage_mb, 1),
        }

    speedup_lo, speedup_hi = 2.62, 4.41

    def coding_stage(n_q: int, cpu_sec_per_q: float, tok_per_q: int, mark_sec_per_q: float, *, splits: int = 1) -> dict[str, Any]:
        replay_cpu_s = splits * min(n_q, 20) * tok_per_q * CPU_READ_SEC_PER_TOK
        mark_s = n_q * mark_sec_per_q
        cpu_total_hr = (splits * CPU_LOAD_SEC + n_q * cpu_sec_per_q + replay_cpu_s + mark_s) / 3600.0
        gpu_fast_hr = (splits * GPU_LOAD_EST_SEC + n_q * (cpu_sec_per_q / speedup_hi) + (replay_cpu_s / speedup_hi) + mark_s) / 3600.0
        gpu_slow_hr = (splits * GPU_LOAD_EST_SEC + n_q * (cpu_sec_per_q / speedup_lo) + (replay_cpu_s / speedup_lo) + mark_s) / 3600.0
        pooled_mb = (n_q * STATE_BYTES_PER_ANSWER_RECORD) / (1024.0 * 1024.0)
        full_tape_gb = (n_q * tok_per_q * TAPE_BYTES_PER_TOKEN) / (1024.0 ** 3)
        return {
            "N": n_q,
            "splits_loaded": splits,
            "cpu_total_hr": round(cpu_total_hr, 2),
            "gpu_hypothetical_4p41x_hr": round(gpu_fast_hr, 2),
            "gpu_hypothetical_2p62x_hr": round(gpu_slow_hr, 2),
            "pooled_states_mb": round(pooled_mb, 1),
            "full_tape_gb": round(full_tape_gb, 2),
        }

    return {
        "cpu_sql_net_sec_per_step": round(CPU_SQL_NET_SEC_PER_STEP, 5),
        "cpu_real_code_sec_per_req_excl_load": round(CPU_REAL_CODE_SEC_PER_REQ_EXCL_LOAD, 2),
        "G1a_trivia": {
            "screen_400": trivia_stage(400, splits=1),
            "screen_800": trivia_stage(800, splits=1),
            "train_1500": trivia_stage(1500, splits=1),
            "confirm_3792_vs_zero_indep": trivia_stage(3792, splits=1),
            "full_lifecycle_5692_3splits": trivia_stage(1500 + 400 + 3792, splits=3),
        },
        "G1b_mbpp_compact_excl_train_and_sandbox_setup": {
            "screen_200": coding_stage(200, CPU_MBPP_AUDIT_SEC_PER_REQ, 750, 2.0, splits=1),
            "confirm_536_15v05_indep": coding_stage(536, CPU_MBPP_AUDIT_SEC_PER_REQ, 750, 2.0, splits=1),
            "confirm_796_20v10_indep": coding_stage(796, CPU_MBPP_AUDIT_SEC_PER_REQ, 750, 2.0, splits=1),
        },
        "G1b_real_commits_excl_train_and_sandbox_setup": {
            "screen_44": coding_stage(44, CPU_REAL_CODE_SEC_PER_REQ_EXCL_LOAD, 4668, 5.0, splits=1),
            "confirm_325_optimistic": coding_stage(325, CPU_REAL_CODE_SEC_PER_REQ_EXCL_LOAD, 4668, 5.0, splits=1),
        },
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gpu-answers",
        type=Path,
        default=DEFAULT_GPU_ANSWERS,
        help="Path to lora_function/evidence/gpu-answers.jsonl (defaults relative to __file__ inside Gamma)",
    )
    args = parser.parse_args(argv)
    if not args.gpu_answers.is_file():
        raise SystemExit(
            f"gpu-answers.jsonl not found at {args.gpu_answers}. "
            "Run from projects/self_transform/error_signals/ or pass --gpu-answers PATH."
        )

    gpu_data = parse_gpu_answers(args.gpu_answers)
    report = {
        "gamma_pin": GAMMA_PIN,
        "gpu_answers_sha256": gpu_data["gpu_answers_sha256"],
        "gpu_parity_status": "UNCLEARED (limit 0.05 intact)",
        "gpu_parity_breaches": gpu_data["parity_breaches"],
        "gpu_timing_overhead": gpu_data["overhead_summary"],
        "gpu_vs_cpu_speedups": gpu_data["speedup_summary"],
        "gpu_12lane_rates": {
            "ran_sec_per_step_plus_asked": gpu_data["gpu_12lane_ran_sec_per_step"],
            "taped_sec_per_step_plus_asked": gpu_data["gpu_12lane_taped_sec_per_step"],
        },
        "policy_p1_mcnemar_sensitivity": mcnemar_sensitivity_grid(),
        "policy_p2_global_topk_ceilings": global_topk_ceiling_grid(),
        "full_lifecycle_cost_ledgers": cost_ledgers(gpu_data),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
