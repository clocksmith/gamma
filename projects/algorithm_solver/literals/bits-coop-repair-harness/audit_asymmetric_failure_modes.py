#!/usr/bin/env python3
"""Separate read-only offline failure-mode & distinct-vector clump post-mortem (`asymmetric_context_dev`).

Zero imports into `option_b_asymmetric_baselines.py` or any receiver decoder.
Reads `asymmetric_search_policy_ablation_raw.json` and enforces a strict, mutually exclusive
hierarchical taxonomy over all 128 cases of every tested search policy:
  - PASS: Submitted repair passes all 26 `FRESH_VERIFIER_INPUTS`.
  - A1_stopped_tier12: Neither `target_mid` nor any fresh-valid equivalent matching `fp20` was
    searched because the receiver stopped early after a Tier-1 or Tier-2 match.
  - A2_outside_tier3_slice: Receiver searched Tier 3 (or aborted on wall budget before reaching
    the target), and neither `target_mid` nor any fresh-valid equivalent matching `fp20` lay in
    the searched candidate set.
  - B_searched_lost_to_diagnostic_alias: At least one fresh-valid repair WAS searched (hence in
    the matched set), and the submitted wrong repair had the EXACT same 12-input diagnostic
    output vector `F(r_sub) == F(r*)` on `PUBLIC_DIAGNOSTIC_INPUTS` (indistinguishable on
    diagnostic inputs, diverged on the 26 fresh verifier inputs).
  - C_searched_lost_to_fp20_hash_collision: At least one fresh-valid repair WAS searched, and
    the submitted wrong repair had a DIFFERENT 12-input diagnostic output vector
    `F(r_sub) != F(r*)` that collided into the same 20-bit fingerprint bin.

Also measures the exact empirical distinct 12-input output vector count `M_vec` and behavioral
equivalence clump-size distribution `c_eq` in Tier 1 (1,341), Tier 2 (341,379), and a Tier-3
sample (`783,360` per group) to replace naive independent-syntax collision estimates with exact
distinct-vector collision rates.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from option_b_asymmetric_dev import (  # noqa: E402
    ASYMMETRIC_GROUPS,
    FRESH_VERIFIER_INPUTS,
    PUBLIC_DIAGNOSTIC_INPUTS,
    MidCoreSpec,
    SurroundingContext,
    build_asymmetric_dev_panel,
    eval_asymmetric_pipeline,
)
from run_asymmetric_search_policy_ablation import _build_tier3_gc_indices  # noqa: E402

_FNV64 = 0xCBF29CE484222325
_MUL1 = 0xBF58476D1CE4E5B9
_MUL2 = 0x94D049BB133111EB


def _st_to_mid(st: list[list[int]] | tuple[tuple[int, ...], ...]) -> MidCoreSpec:
    (g_op, g_k), (c_op, c_a, c_b), (b_op, b_hi) = st
    return MidCoreSpec(int(g_op), int(g_k), int(c_op), int(c_a), int(c_b), int(b_op), int(b_hi))


def _was_target_mid_in_searched_space(
    buggy: MidCoreSpec,
    target: MidCoreSpec,
    *,
    tier1_searched: int,
    tier2_searched: int,
    tier3_searched: int,
    gc_set: set[int],
) -> bool:
    """Exact check whether `target` itself was evaluated by the arm's searched tiers."""
    diff = len(target.diff_sites(buggy))
    if diff == 1:
        return tier1_searched >= 1341
    if diff == 2:
        return tier2_searched >= 341379
    if diff == 3:
        if tier3_searched <= 0:
            return False
        bug_g = buggy.g_op * 16 + buggy.g_k
        g_alt = [i for i in range(64) if i != bug_g]
        c_alt = [
            (co, ca, cb)
            for co in range(8)
            for ca in range(16)
            for cb in range(8)
            if (co, ca, cb) != (buggy.c_op, buggy.c_a, buggy.c_b)
        ]
        g_pos = g_alt.index(target.g_op * 16 + target.g_k)
        c_pos = c_alt.index((target.c_op, target.c_a, target.c_b))
        flat_gc = g_pos * 1023 + c_pos
        return flat_gc in gc_set
    return False


def _audit_arm_failure_modes(
    tasks: list[Any],
    arm_rec: dict[str, Any],
) -> dict[str, Any]:
    tmap = {t.task_id: t for t in tasks}
    cfg = arm_rec["config"]
    gc_list = _build_tier3_gc_indices(cfg["max_3site_gc_pairs"], cfg["tier3_order"])
    gc_set = set(gc_list)

    # Pre-compute target fresh-verifier signatures & public diagnostic vectors
    target_fresh: dict[str, tuple[int, ...]] = {}
    target_pub: dict[str, tuple[int, ...]] = {}
    for t in tasks:
        target_fresh[t.task_id] = tuple(eval_asymmetric_pipeline(x, t.surrounding_ctx, t.target_mid) for x in FRESH_VERIFIER_INPUTS)
        target_pub[t.task_id] = tuple(eval_asymmetric_pipeline(x, t.surrounding_ctx, t.target_mid) for x in PUBLIC_DIAGNOSTIC_INPUTS)

    cats = (
        "PASS",
        "A1_stopped_tier12",
        "A2_outside_tier3_slice",
        "B_searched_lost_to_diagnostic_alias",
        "C_searched_lost_to_fp20_hash_collision",
    )

    def _empty_bucket() -> dict[str, int]:
        return {c: 0 for c in cats}

    overall = _empty_bucket()
    by_site: dict[str, dict[str, int]] = {"1_site": _empty_bucket(), "2_site": _empty_bucket(), "3_site": _empty_bucket()}
    target_itself_searched_by_site = {"1_site": 0, "2_site": 0, "3_site": 0}
    any_fresh_valid_in_matches_by_site = {"1_site": 0, "2_site": 0, "3_site": 0}
    tier3_target_hits_unstopped = 0

    for pc in arm_rec["per_case"]:
        tid = pc["task_id"]
        t = tmap[tid]
        sk = f"{t.site_diff_count}_site"
        ctx = t.surrounding_ctx
        t_fresh = target_fresh[tid]
        t_pub = target_pub[tid]

        # Check whether target_mid itself was in the searched space
        target_searched = _was_target_mid_in_searched_space(
            t.buggy_mid,
            t.target_mid,
            tier1_searched=pc["tier1_searched"],
            tier2_searched=pc["tier2_searched"],
            tier3_searched=pc["tier3_searched"],
            gc_set=gc_set,
        )
        if target_searched:
            target_itself_searched_by_site[sk] += 1
        if t.site_diff_count == 3 and _was_target_mid_in_searched_space(
            t.buggy_mid, t.target_mid, tier1_searched=1341, tier2_searched=341379, tier3_searched=1, gc_set=gc_set
        ):
            tier3_target_hits_unstopped += 1

        # Check all matched candidates across m1, m2, m3 for fresh-verifier validity
        all_matched = [_st_to_mid(st) for st in (pc["m1_mids"] + pc["m2_mids"] + pc["m3_mids"])]
        has_fresh_valid_matched = any(
            tuple(eval_asymmetric_pipeline(x, ctx, m) for x in FRESH_VERIFIER_INPUTS) == t_fresh
            for m in all_matched
        )
        if has_fresh_valid_matched:
            any_fresh_valid_in_matches_by_site[sk] += 1

        if pc["passed"]:
            cat = "PASS"
        elif not (target_searched or has_fresh_valid_matched):
            if pc["stopped_early_tier"] in ("tier1", "tier2"):
                cat = "A1_stopped_tier12"
            else:
                cat = "A2_outside_tier3_slice"
        else:
            # A fresh-valid repair WAS searched (and therefore matched fp20!), yet submitted repair failed!
            assert pc["chosen_mid"] is not None, f"Unexpected None chosen_mid when fresh-valid matched on {tid}"
            chosen_mid = _st_to_mid(pc["chosen_mid"])
            chosen_pub = tuple(eval_asymmetric_pipeline(x, ctx, chosen_mid) for x in PUBLIC_DIAGNOSTIC_INPUTS)
            if chosen_pub == t_pub:
                cat = "B_searched_lost_to_diagnostic_alias"
            else:
                cat = "C_searched_lost_to_fp20_hash_collision"

        overall[cat] += 1
        by_site[sk][cat] += 1

    # Strict mutual exclusivity & completeness assertion
    assert sum(overall.values()) == len(tasks)
    for sk, d in by_site.items():
        expected_n = 64 if sk == "3_site" else 32
        assert sum(d.values()) == expected_n

    return {
        "overall_mutually_exclusive_counts": overall,
        "by_site_mutually_exclusive_counts": by_site,
        "target_mid_searched_counts": target_itself_searched_by_site,
        "any_fresh_valid_matched_counts": any_fresh_valid_in_matches_by_site,
        "tier3_targets_in_configured_slice_ignoring_early_stop": tier3_target_hits_unstopped,
    }


def _eval_vec_hashes_64(
    ctx: SurroundingContext,
    w_in: np.ndarray,
    alive1: np.ndarray,
    b_op: np.ndarray,
    b_hi: np.ndarray,
    probe_slices: list[tuple[int, int]],
) -> np.ndarray:
    """Compute full 64-bit SplitMix64 hashes of the 12-input output vector F(r) (collision prob < 1e-7 on 1M)."""
    n_rows, n_cols = w_in.shape
    hi = 300 + 8 * b_hi
    gt = w_in > hi
    alive = alive1 & ~((b_op == 1) & gt)
    w = w_in.copy()
    hi_b = np.broadcast_to(hi, (n_rows, n_cols))
    m0 = (b_op == 0) & gt
    if np.any(m0):
        w[m0] = hi_b[m0]
    m2 = (b_op == 2) & gt
    if np.any(m2):
        w[m2] = w[m2] % hi_b[m2]
    m3 = (b_op == 3) & gt
    if np.any(m3):
        hm = hi_b[m3]
        w[m3] = hm + (w[m3] - hm) // 2

    with np.errstate(over="ignore"):
        h = np.full(n_rows, np.uint64(_FNV64), dtype=np.uint64)
        u30 = np.uint64(30)
        u27 = np.uint64(27)
        u31 = np.uint64(31)
        um1 = np.uint64(_MUL1)
        um2 = np.uint64(_MUL2)
        out_empty = np.int64(ctx.out_bias - 17)
        neg_inf = np.int64(-(1 << 62))
        for s0, s1 in probe_slices:
            ws = w[:, s0:s1]
            al = alive[:, s0:s1]
            if s1 - s0 == 1:
                a0 = al[:, 0]
                w0 = ws[:, 0]
                base = w0 * 2 + 1 if ctx.out_agg == 1 else w0
                y = np.where(a0, base * ctx.out_scale + ctx.out_bias, out_empty)
            else:
                cnt = al.sum(axis=1)
                if ctx.out_agg == 0:
                    base = np.where(al, ws, 0).sum(axis=1)
                elif ctx.out_agg == 1:
                    base = np.where(al, ws, neg_inf).max(axis=1) * 2 + cnt
                elif ctx.out_agg == 2:
                    idx1 = np.cumsum(al, axis=1)
                    base = np.where(al, idx1 * ws, 0).sum(axis=1)
                else:
                    idx1 = np.cumsum(al, axis=1)
                    base = np.where(al, np.where((idx1 & 1) == 1, ws, -ws), 0).sum(axis=1)
                y = np.where(cnt == 0, out_empty, base * ctx.out_scale + ctx.out_bias)
            h ^= y.view(np.uint64)
            h = (h ^ (h >> u30)) * um1
            h = (h ^ (h >> u27)) * um2
            h ^= h >> u31
        return h


def _stage1_all(ctx: SurroundingContext) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    slices: list[tuple[int, int]] = []
    flat: list[int] = []
    pos = 0
    for xs in PUBLIC_DIAGNOSTIC_INPUTS:
        flat.extend(xs)
        slices.append((pos, pos + len(xs)))
        pos += len(xs)
    u = np.array(flat, dtype=np.int64) * ctx.in_scale + ctx.in_shift
    g_ops = np.repeat(np.arange(4, dtype=np.int64), 16)[:, None]
    ks = (np.tile(np.arange(16, dtype=np.int64), 4) + 1)[:, None]
    u2 = u[None, :]
    lt = u2 < ks
    v = np.where(
        g_ops == 0, np.where(lt, ks, u2),
        np.where(g_ops == 1, u2, np.where(g_ops == 2, np.where(lt, 0, u2), np.where(lt, 2 * ks - u2, u2))),
    )
    alive1 = np.where(g_ops == 1, ~lt, True)
    return v, alive1, slices


def _stage2(v: np.ndarray, c_op: np.ndarray, c_a: np.ndarray, c_b: np.ndarray) -> np.ndarray:
    w = np.empty_like(v)
    c0 = c_op[:, 0]
    for op in range(8):
        m = c0 == op
        if not np.any(m):
            continue
        vm, ca, cb = v[m], c_a[m], c_b[m]
        if op == 0: w[m] = vm * (ca + 2) + cb
        elif op == 1: w[m] = vm * (ca + 2) - (cb + 1)
        elif op == 2: w[m] = vm * vm + (ca + 1) * vm + cb
        elif op == 3: w[m] = (vm + cb) // (ca + 2) + 1
        elif op == 4: w[m] = ((vm + cb) // (ca + 2)) * (ca + 2)
        elif op == 5: w[m] = (vm % (ca + 3)) * 18 + cb + (vm // 2)
        elif op == 6: w[m] = np.where(vm >= 8, vm + (ca + 2) + cb, vm + cb)
        else: w[m] = np.bitwise_xor(vm, ca + 1) + cb
    return w


def measure_distinct_output_vector_clumping() -> dict[str, Any]:
    """Measure exact distinct 12-input output vector counts `M_vec` and clump sizes `c_eq` across all 8 groups."""
    t2_ratios: list[float] = []
    t2_mean_clumps: list[float] = []
    t2_max_clumps: list[int] = []
    t2_distinct_counts: list[int] = []
    t3_sample_ratios: list[float] = []
    t3_sample_mean_clumps: list[float] = []
    t3_sample_max_clumps: list[int] = []
    t3_sample_distinct_counts: list[int] = []
    per_group: dict[str, Any] = {}

    gc_sample = _build_tier3_gc_indices(3072, "permuted")  # 783,360 permuted Tier-3 sample per group

    for ctx, bug in ASYMMETRIC_GROUPS:
        v64, al64, slices = _stage1_all(ctx)
        bug_g = bug.g_op * 16 + bug.g_k
        g_alt = [i for i in range(64) if i != bug_g]
        c_alt = [(co, ca, cb) for co in range(8) for ca in range(16) for cb in range(8) if (co, ca, cb) != (bug.c_op, bug.c_a, bug.c_b)]
        b_alt = [(bo, bh) for bo in range(4) for bh in range(64) if (bo, bh) != (bug.b_op, bug.b_hi)]
        bo_255 = np.array([x[0] for x in b_alt], dtype=np.int64)
        bh_255 = np.array([x[1] for x in b_alt], dtype=np.int64)
        co_1023 = np.array([x[0] for x in c_alt], dtype=np.int64)
        ca_1023 = np.array([x[1] for x in c_alt], dtype=np.int64)
        cb_1023 = np.array([x[2] for x in c_alt], dtype=np.int64)

        # Tier 2 (all 341,379)
        t2_hashes: list[np.ndarray] = []
        w_g = _stage2(v64[g_alt], np.full((63, 1), bug.c_op), np.full((63, 1), bug.c_a), np.full((63, 1), bug.c_b))
        t2_hashes.append(_eval_vec_hashes_64(ctx, np.repeat(w_g, 255, axis=0), np.repeat(al64[g_alt], 255, axis=0), np.tile(bo_255, 63)[:, None], np.tile(bh_255, 63)[:, None], slices))
        g_arr = np.repeat(np.array(g_alt, dtype=np.int64), 1023)
        co_arr, ca_arr, cb_arr = np.tile(co_1023, 63), np.tile(ca_1023, 63), np.tile(cb_1023, 63)
        for s in range(0, g_arr.size, 16384):
            sl = slice(s, min(s + 16384, g_arr.size))
            n = sl.stop - sl.start
            w_ch = _stage2(v64[g_arr[sl]], co_arr[sl, None], ca_arr[sl, None], cb_arr[sl, None])
            t2_hashes.append(_eval_vec_hashes_64(ctx, w_ch, al64[g_arr[sl]], np.full((n, 1), bug.b_op), np.full((n, 1), bug.b_hi), slices))
        w_c = _stage2(np.broadcast_to(v64[bug_g : bug_g + 1], (1023, v64.shape[1])), co_1023[:, None], ca_1023[:, None], cb_1023[:, None])
        al_b = al64[bug_g : bug_g + 1]
        for cs in range(0, 1023, 64):
            ce = min(cs + 64, 1023); nc = ce - cs
            t2_hashes.append(_eval_vec_hashes_64(ctx, np.repeat(w_c[cs:ce], 255, axis=0), np.broadcast_to(al_b, (nc * 255, al64.shape[1])), np.tile(bo_255, nc)[:, None], np.tile(bh_255, nc)[:, None], slices))
        all_t2 = np.concatenate(t2_hashes)
        _, t2_cnts = np.unique(all_t2, return_counts=True)
        m2 = int(t2_cnts.size)
        t2_distinct_counts.append(m2)
        t2_ratios.append(m2 / all_t2.size)
        t2_mean_clumps.append(all_t2.size / m2)
        t2_max_clumps.append(int(t2_cnts.max()))

        # Tier 3 permuted sample (783,360 = 4.77% of 16,434,492)
        t3_hashes: list[np.ndarray] = []
        for cs in range(0, len(gc_sample), 64):
            batch = gc_sample[cs : cs + 64]; nb = len(batch)
            gb = np.array([g_alt[idx // 1023] for idx in batch], dtype=np.int64)
            ci = [idx % 1023 for idx in batch]
            w_gc = _stage2(v64[gb], co_1023[ci][:, None], ca_1023[ci][:, None], cb_1023[ci][:, None])
            t3_hashes.append(_eval_vec_hashes_64(ctx, np.repeat(w_gc, 255, axis=0), np.repeat(al64[gb], 255, axis=0), np.tile(bo_255, nb)[:, None], np.tile(bh_255, nb)[:, None], slices))
        all_t3 = np.concatenate(t3_hashes)
        _, t3_cnts = np.unique(all_t3, return_counts=True)
        m3 = int(t3_cnts.size)
        t3_sample_distinct_counts.append(m3)
        t3_sample_ratios.append(m3 / all_t3.size)
        t3_sample_mean_clumps.append(all_t3.size / m3)
        t3_sample_max_clumps.append(int(t3_cnts.max()))

        # Empirical exact P(>=1 false Tier-2 20-bit collision) = 1 - exp(-M2 / 2^20)
        p_false_t2 = 1.0 - float(np.exp(-m2 / (1 << 20)))
        per_group[ctx.group_id] = {
            "tier2_candidates": int(all_t2.size),
            "tier2_distinct_output_vectors": m2,
            "tier2_mean_clump_size": round(all_t2.size / m2, 3),
            "tier2_max_clump_size": int(t2_cnts.max()),
            "tier2_exact_p_false_fp20_collision": round(p_false_t2, 4),
            "tier3_sample_candidates": int(all_t3.size),
            "tier3_sample_distinct_output_vectors": m3,
            "tier3_sample_mean_clump_size": round(all_t3.size / m3, 3),
            "tier3_sample_max_clump_size": int(t3_cnts.max()),
        }

    mean_m2 = sum(t2_distinct_counts) / len(t2_distinct_counts)
    mean_c2 = sum(t2_mean_clumps) / len(t2_mean_clumps)
    mean_m3_sample = sum(t3_sample_distinct_counts) / len(t3_sample_distinct_counts)
    mean_c3_sample = sum(t3_sample_mean_clumps) / len(t3_sample_mean_clumps)
    # Note: in a 4.77% sample of Tier 3, observed clump size is a LOWER BOUND on full-Tier-3 clump size
    # (because more collisions merge when all 16.43M candidates are included -> M_vec_full <= 16.43M / mean_c3_sample)!
    est_m3_upper = 16434492 / mean_c3_sample

    return {
        "groups_measured": len(ASYMMETRIC_GROUPS),
        "tier2_mean_distinct_output_vectors": round(mean_m2, 1),
        "tier2_mean_clump_size_c_eq": round(mean_c2, 3),
        "tier2_max_clump_size_across_groups": max(t2_max_clumps),
        "tier2_distinct_vec_p_false_fp20_collision": round(1.0 - float(np.exp(-mean_m2 / (1 << 20))), 4),
        "tier3_783k_sample_mean_distinct_output_vectors": round(mean_m3_sample, 1),
        "tier3_783k_sample_mean_clump_size_c_eq_lower_bound": round(mean_c3_sample, 3),
        "tier3_783k_sample_max_clump_size": max(t3_sample_max_clumps),
        "tier3_783k_sample_p_zero_false_fp20_collision": round(float(np.exp(-mean_m3_sample / (1 << 20))), 4),
        "tier3_full_16_43m_distinct_vec_upper_bound": round(est_m3_upper, 0),
        "tier3_full_16_43m_expected_false_distinct_vec_bins_upper_bound": round(est_m3_upper / (1 << 20), 2),
        "per_group": per_group,
    }


def main() -> int:
    raw_path = HERE / "asymmetric_search_policy_ablation_raw.json"
    if not raw_path.exists():
        raise FileNotFoundError(f"Run run_asymmetric_search_policy_ablation.py first to produce {raw_path}")
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    tasks = build_asymmetric_dev_panel()

    arm_audits: dict[str, Any] = {}
    print("=== MUTUALLY EXCLUSIVE OFFLINE FAILURE-MODE AUDIT (PASS + A1 + A2 + B + C = 128) ===")
    for name, arm_rec in raw["arms"].items():
        aud = _audit_arm_failure_modes(tasks, arm_rec)
        arm_audits[name] = {
            "passed": arm_rec["passed"],
            "pass_rate": arm_rec["pass_rate"],
            "by_site_diff_count": arm_rec["by_site_diff_count"],
            "wall_s": arm_rec["budget"]["total_charged_wall_s"],
            "budget_exhausted_cases": arm_rec["budget"]["budget_exhausted_cases"],
            "total_candidates_searched": arm_rec["total_candidates_searched"],
            **aud,
        }
        ov = aud["overall_mutually_exclusive_counts"]
        s3 = aud["by_site_mutually_exclusive_counts"]["3_site"]
        print(
            f"  {name:32s} PASS={ov['PASS']:3d} | A1_stop12={ov['A1_stopped_tier12']:2d} "
            f"A2_outT3={ov['A2_outside_tier3_slice']:2d} B_alias={ov['B_searched_lost_to_diagnostic_alias']:2d} "
            f"C_hash={ov['C_searched_lost_to_fp20_hash_collision']:2d} | "
            f"3site(P={s3['PASS']}, A1={s3['A1_stopped_tier12']}, A2={s3['A2_outside_tier3_slice']}, "
            f"B={s3['B_searched_lost_to_diagnostic_alias']}, C={s3['C_searched_lost_to_fp20_hash_collision']}) "
            f"[T3_in_slice={aud['tier3_targets_in_configured_slice_ignoring_early_stop']}/64]"
        )

    print("\n=== EMPIRICAL DISTINCT 12-INPUT OUTPUT VECTOR CLUMPING (`M_vec`, `c_eq`) ===")
    clump = measure_distinct_output_vector_clumping()
    print(
        f"  Tier 2 (341,379 cands): mean distinct F(r) = {clump['tier2_mean_distinct_output_vectors']:,.1f}, "
        f"mean clump c_eq = {clump['tier2_mean_clump_size_c_eq']:.2f} (max={clump['tier2_max_clump_size_across_groups']}), "
        f"exact P(>=1 false fp20) = {clump['tier2_distinct_vec_p_false_fp20_collision']*100:.1f}%"
    )
    print(
        f"  Tier 3 (783,360 sample): mean distinct F(r) = {clump['tier3_783k_sample_mean_distinct_output_vectors']:,.1f}, "
        f"mean clump c_eq >= {clump['tier3_783k_sample_mean_clump_size_c_eq_lower_bound']:.2f} (max={clump['tier3_783k_sample_max_clump_size']}), "
        f"P(0 false fp20 in 783k) = {clump['tier3_783k_sample_p_zero_false_fp20_collision']*100:.1f}%"
    )
    print(
        f"  Full Tier 3 (16.43M) distinct-vector upper bound: <= {clump['tier3_full_16_43m_distinct_vec_upper_bound']:,.0f} "
        f"(<= {clump['tier3_full_16_43m_expected_false_distinct_vec_bins_upper_bound']:.2f} false distinct vectors/bin)"
    )

    out_path = HERE / "asymmetric_search_policy_ablation_receipt.json"
    summary = {
        "schema": "bits-option-b-asymmetric-search-policy-audit/v1",
        "family": "asymmetric_context_dev",
        "read_only_offline_audit": True,
        "zero_imports_into_baselines": True,
        "jupiter_reserved": False,
        "gpu_spend_usd": 0.0,
        "holdout_authored": False,
        "distinct_output_vector_clumping": clump,
        "arm_failure_mode_audits": arm_audits,
    }
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
