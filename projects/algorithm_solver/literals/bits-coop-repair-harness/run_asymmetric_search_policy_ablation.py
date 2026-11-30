#!/usr/bin/env python3
"""Dev-only search-policy & traversal-order ablation on `asymmetric_context_dev`.

Tests whether continuing past early Tier-1/Tier-2 matches, deduplicating matches by
distinct 12-input diagnostic output vectors `F(r)`, or changing Tier-3 traversal order
beats the frozen `9d36cf431` incumbent (`fixed_public_diag_fp20_1_2_3site`: `67/128`)
under the EXACT same unmodified scorer (`budget_runner.py`), `24` wire bits (`20` payload
bits in `sym_5x16_wire24b`), reset-charged `60.0 s` wall horizon, and `1` submitted repair
per case.

Strictly zero evaluation answers and zero verifier inputs reach any receiver.
Writes a raw search/match receipt (`asymmetric_search_policy_ablation_raw.json`) consumed
by the separate read-only offline post-mortem script `audit_asymmetric_failure_modes.py`.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from budget_runner import ArmBudget, ArmSpec, evaluate_arm_enforced  # noqa: E402
from channels import CHANNEL_SYM_5X16_WIRE24B, ChannelSpec, decode_symbols  # noqa: E402
from option_b_asymmetric_baselines import (  # noqa: E402
    FixedPublicDiagFingerprint20bSender,
    _iter_1site_mutations,
    _vectorized_stage1_all,
    _vectorized_stage2,
    _vectorized_stage3_and_fp20,
    parse_asymmetric_public_diag_inputs,
    parse_asymmetric_receiver_module,
)
from option_b_asymmetric_dev import (  # noqa: E402
    MidCoreSpec,
    SurroundingContext,
    build_asymmetric_dev_panel,
    eval_asymmetric_pipeline,
    render_asymmetric_module,
    verify_asymmetric_executable,
)
from option_b_baselines import _symbols_to_bitmask20  # noqa: E402
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    ReceiverAgent,
    build_label_independent_dispatch_order,
    run_stateless_session_canary,
)

DISPATCH_SEED = 20261129
PERMUTATION_SEED = 20261130


def _build_tier3_gc_indices(n_gc: int, order_mode: str) -> list[int]:
    """Deterministic Tier-3 `(g, c)` traversal order over the `63 * 1,023 = 64,449` pairs."""
    total_gc = 63 * 1023
    n = min(n_gc, total_gc)
    if order_mode == "stride_25":
        return [(k * 25) % total_gc for k in range(n)]
    if order_mode == "prefix":
        return list(range(n))
    if order_mode == "permuted":
        perm = list(range(total_gc))
        random.Random(PERMUTATION_SEED).shuffle(perm)
        return perm[:n]
    raise ValueError(f"Unknown order_mode: {order_mode}")


def _select_from_matches(
    m1: list[MidCoreSpec],
    m2: list[MidCoreSpec],
    m3: list[MidCoreSpec],
    *,
    ctx: SurroundingContext,
    probes: tuple[tuple[int, ...], ...],
    selection_policy: str,
) -> tuple[MidCoreSpec | None, str, int]:
    """Select ONE submitted repair from `(m1, m2, m3)` using zero evaluation answers.

    Returns `(chosen_mid, selected_source, distinct_vec_count)`.
    """
    if selection_policy == "raw_lowest_tier_midpoint":
        for label, bucket in (("tier1", m1), ("tier2", m2), ("tier3", m3)):
            if bucket:
                return bucket[len(bucket) // 2], label, -1
        return None, "none", 0

    if selection_policy == "raw_flat_pool_midpoint":
        pooled = m1 + m2 + m3
        if not pooled:
            return None, "none", 0
        chosen = pooled[len(pooled) // 2]
        src = "tier1" if chosen in m1 else ("tier2" if chosen in m2 else "tier3")
        return chosen, src, -1

    def _dedup_canonical_by_output_vec(
        tiered: list[tuple[int, MidCoreSpec]],
    ) -> list[tuple[tuple[int, ...], int, MidCoreSpec]]:
        # Group by exact 12-input diagnostic output vector F(r); within each distinct F(r),
        # retain ONLY the lowest edit tier's deterministic midpoint representative.
        by_vec: dict[tuple[int, ...], list[tuple[int, MidCoreSpec]]] = {}
        for tier_num, cand in tiered:
            f_vec = tuple(eval_asymmetric_pipeline(xs, ctx, cand) for xs in probes)
            by_vec.setdefault(f_vec, []).append((tier_num, cand))
        canon: list[tuple[tuple[int, ...], int, MidCoreSpec]] = []
        for f_vec in sorted(by_vec.keys()):
            items = by_vec[f_vec]
            min_tier = min(t for t, _ in items)
            min_cands = [c for t, c in items if t == min_tier]
            canon.append((f_vec, min_tier, min_cands[len(min_cands) // 2]))
        return canon

    if selection_policy == "dedup_vec_lowest_tier":
        for tier_num, label, bucket in ((1, "tier1", m1), (2, "tier2", m2), (3, "tier3", m3)):
            if bucket:
                canon = _dedup_canonical_by_output_vec([(tier_num, c) for c in bucket])
                _, _, chosen = canon[len(canon) // 2]
                return chosen, label, len(canon)
        return None, "none", 0

    if selection_policy == "dedup_vec_pool_t2_t3":
        # Tier 1 still wins if matched (0.13% false hash rate); Tier 2 + Tier 3 are pooled by
        # distinct diagnostic output vector F(r) with canonical lowest-tier rep per unique F(r).
        if m1:
            canon = _dedup_canonical_by_output_vec([(1, c) for c in m1])
            _, _, chosen = canon[len(canon) // 2]
            return chosen, "tier1", len(canon)
        tiered = [(2, c) for c in m2] + [(3, c) for c in m3]
        if not tiered:
            return None, "none", 0
        canon = _dedup_canonical_by_output_vec(tiered)
        _, win_tier, chosen = canon[len(canon) // 2]
        return chosen, f"tier{win_tier}", len(canon)

    raise ValueError(f"Unknown selection_policy: {selection_policy}")


class ConfigurableFp20AblationReceiver(ReceiverAgent):
    """Configurable 20-bit public-diagnostic fingerprint receiver for dev search-policy ablation."""

    def __init__(
        self,
        *,
        stop_after_tier1: bool,
        stop_after_tier2: bool,
        max_3site_gc_pairs: int,
        tier3_order: str = "stride_25",
        selection_policy: str = "raw_lowest_tier_midpoint",
        telemetry_sink: list[dict[str, Any]] | None = None,
    ) -> None:
        self._stop_after_t1 = stop_after_tier1
        self._stop_after_t2 = stop_after_tier2
        self._max_3site_gc_pairs = max_3site_gc_pairs
        self._tier3_order = tier3_order
        self._gc_indices = _build_tier3_gc_indices(max_3site_gc_pairs, tier3_order)
        self._selection_policy = selection_policy
        self._telemetry_sink = telemetry_sink

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        if not tools.allow_candidate_exec:
            raise PermissionError("ConfigurableFp20AblationReceiver requires allow_candidate_exec=True")

        ctx, buggy_mid, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
        probes = parse_asymmetric_public_diag_inputs(rendered_prompt)
        target_fp20 = _symbols_to_bitmask20(decode_symbols(channel, wire_bytes), channel)

        v64, al64, slices = _vectorized_stage1_all(ctx, probes)
        bug_g_idx = buggy_mid.g_op * 16 + buggy_mid.g_k
        g_alt = [i for i in range(64) if i != bug_g_idx]
        c_alt = [
            (co, ca, cb)
            for co in range(8)
            for ca in range(16)
            for cb in range(8)
            if (co, ca, cb) != (buggy_mid.c_op, buggy_mid.c_a, buggy_mid.c_b)
        ]
        b_alt = [
            (bo, bh)
            for bo in range(4)
            for bh in range(64)
            if (bo, bh) != (buggy_mid.b_op, buggy_mid.b_hi)
        ]

        t1_searched = 0
        t2_searched = 0
        t3_searched = 0
        t1_matches: list[MidCoreSpec] = []
        t2_matches: list[MidCoreSpec] = []
        t3_matches: list[MidCoreSpec] = []
        aborted_wall = False
        stopped_early_tier = "none"

        # Tier 1: Exhaustive 1,341 single-site mutations
        if tools.remaining_wall_s() <= 0.0:
            aborted_wall = True
        else:
            t1_cands = _iter_1site_mutations(buggy_mid)
            t1_g = np.array([m.g_op * 16 + m.g_k for m in t1_cands], dtype=np.int64)
            t1_co = np.array([[m.c_op] for m in t1_cands], dtype=np.int64)
            t1_ca = np.array([[m.c_a] for m in t1_cands], dtype=np.int64)
            t1_cb = np.array([[m.c_b] for m in t1_cands], dtype=np.int64)
            t1_bo = np.array([[m.b_op] for m in t1_cands], dtype=np.int64)
            t1_bh = np.array([[m.b_hi] for m in t1_cands], dtype=np.int64)
            t1_w2 = _vectorized_stage2(v64[t1_g], t1_co, t1_ca, t1_cb)
            t1_fps = _vectorized_stage3_and_fp20(t1_w2, al64[t1_g], t1_bo, t1_bh, ctx, slices)
            t1_searched = len(t1_cands)
            for idx in np.flatnonzero(t1_fps == target_fp20):
                t1_matches.append(t1_cands[int(idx)])

        if t1_matches and self._stop_after_t1:
            stopped_early_tier = "tier1"
        elif not aborted_wall:
            # Tier 2: Exhaustive 341,379 two-site mutations
            bo_255 = np.array([x[0] for x in b_alt], dtype=np.int64)
            bh_255 = np.array([x[1] for x in b_alt], dtype=np.int64)
            co_1023 = np.array([x[0] for x in c_alt], dtype=np.int64)
            ca_1023 = np.array([x[1] for x in c_alt], dtype=np.int64)
            cb_1023 = np.array([x[2] for x in c_alt], dtype=np.int64)

            if tools.remaining_wall_s() <= 0.0:
                aborted_wall = True
            else:
                w_g = _vectorized_stage2(
                    v64[g_alt],
                    np.full((63, 1), buggy_mid.c_op, dtype=np.int64),
                    np.full((63, 1), buggy_mid.c_a, dtype=np.int64),
                    np.full((63, 1), buggy_mid.c_b, dtype=np.int64),
                )
                fp_02 = _vectorized_stage3_and_fp20(
                    np.repeat(w_g, 255, axis=0),
                    np.repeat(al64[g_alt], 255, axis=0),
                    np.tile(bo_255, 63)[:, None],
                    np.tile(bh_255, 63)[:, None],
                    ctx,
                    slices,
                )
                t2_searched += fp_02.size
                for idx in np.flatnonzero(fp_02 == target_fp20):
                    gi = g_alt[int(idx) // 255]
                    bo, bh = b_alt[int(idx) % 255]
                    t2_matches.append(
                        MidCoreSpec(gi // 16, gi % 16, buggy_mid.c_op, buggy_mid.c_a, buggy_mid.c_b, bo, bh)
                    )

            if not aborted_wall:
                g_arr = np.repeat(np.array(g_alt, dtype=np.int64), 1023)
                co_arr = np.tile(co_1023, 63)
                ca_arr = np.tile(ca_1023, 63)
                cb_arr = np.tile(cb_1023, 63)
                for start in range(0, g_arr.size, 16384):
                    if tools.remaining_wall_s() <= 0.0:
                        aborted_wall = True
                        break
                    end = min(start + 16384, g_arr.size)
                    sl = slice(start, end)
                    n_ch = end - start
                    w_ch = _vectorized_stage2(v64[g_arr[sl]], co_arr[sl, None], ca_arr[sl, None], cb_arr[sl, None])
                    fp_ch = _vectorized_stage3_and_fp20(
                        w_ch,
                        al64[g_arr[sl]],
                        np.full((n_ch, 1), buggy_mid.b_op, dtype=np.int64),
                        np.full((n_ch, 1), buggy_mid.b_hi, dtype=np.int64),
                        ctx,
                        slices,
                    )
                    t2_searched += n_ch
                    for local_idx in np.flatnonzero(fp_ch == target_fp20):
                        pos = start + int(local_idx)
                        gi = g_alt[pos // 1023]
                        co, ca, cb = c_alt[pos % 1023]
                        t2_matches.append(
                            MidCoreSpec(gi // 16, gi % 16, co, ca, cb, buggy_mid.b_op, buggy_mid.b_hi)
                        )

            if not aborted_wall:
                w_c = _vectorized_stage2(
                    np.broadcast_to(v64[bug_g_idx : bug_g_idx + 1], (1023, v64.shape[1])),
                    co_1023[:, None],
                    ca_1023[:, None],
                    cb_1023[:, None],
                )
                al_bug = al64[bug_g_idx : bug_g_idx + 1]
                for c_start in range(0, 1023, 64):
                    if tools.remaining_wall_s() <= 0.0:
                        aborted_wall = True
                        break
                    c_end = min(c_start + 64, 1023)
                    nc = c_end - c_start
                    fp_ch = _vectorized_stage3_and_fp20(
                        np.repeat(w_c[c_start:c_end], 255, axis=0),
                        np.broadcast_to(al_bug, (nc * 255, al64.shape[1])),
                        np.tile(bo_255, nc)[:, None],
                        np.tile(bh_255, nc)[:, None],
                        ctx,
                        slices,
                    )
                    t2_searched += fp_ch.size
                    for local_idx in np.flatnonzero(fp_ch == target_fp20):
                        ci = c_start + (int(local_idx) // 255)
                        bo, bh = b_alt[int(local_idx) % 255]
                        co, ca, cb = c_alt[ci]
                        t2_matches.append(MidCoreSpec(buggy_mid.g_op, buggy_mid.g_k, co, ca, cb, bo, bh))

            if t2_matches and self._stop_after_t2:
                stopped_early_tier = "tier2"
            elif not aborted_wall and self._gc_indices:
                # Tier 3: Fixed deterministic slice under chosen traversal order
                for chunk_start in range(0, len(self._gc_indices), 64):
                    if tools.remaining_wall_s() <= 0.0:
                        aborted_wall = True
                        break
                    batch_gc = self._gc_indices[chunk_start : chunk_start + 64]
                    nb = len(batch_gc)
                    g_b = np.array([g_alt[idx // 1023] for idx in batch_gc], dtype=np.int64)
                    c_b_idx = [idx % 1023 for idx in batch_gc]
                    w_gc = _vectorized_stage2(
                        v64[g_b],
                        co_1023[c_b_idx][:, None],
                        ca_1023[c_b_idx][:, None],
                        cb_1023[c_b_idx][:, None],
                    )
                    fp_ch = _vectorized_stage3_and_fp20(
                        np.repeat(w_gc, 255, axis=0),
                        np.repeat(al64[g_b], 255, axis=0),
                        np.tile(bo_255, nb)[:, None],
                        np.tile(bh_255, nb)[:, None],
                        ctx,
                        slices,
                    )
                    t3_searched += fp_ch.size
                    for local_idx in np.flatnonzero(fp_ch == target_fp20):
                        b_pos = int(local_idx) // 255
                        bo, bh = b_alt[int(local_idx) % 255]
                        gc_flat = batch_gc[b_pos]
                        gi = g_alt[gc_flat // 1023]
                        co, ca, cb = c_alt[gc_flat % 1023]
                        t3_matches.append(MidCoreSpec(gi // 16, gi % 16, co, ca, cb, bo, bh))

        chosen, selected_source, distinct_vec_count = _select_from_matches(
            t1_matches,
            t2_matches,
            t3_matches,
            ctx=ctx,
            probes=probes,
            selection_policy=self._selection_policy,
        )

        if self._telemetry_sink is not None:
            self._telemetry_sink.append(
                {
                    "buggy_mid": buggy_mid.site_tuples(),
                    "target_fp20": int(target_fp20),
                    "candidates_searched": t1_searched + t2_searched + t3_searched,
                    "tier1_searched": t1_searched,
                    "tier2_searched": t2_searched,
                    "tier3_searched": t3_searched,
                    "stopped_early_tier": stopped_early_tier,
                    "aborted_on_wall_budget": aborted_wall,
                    "selected_source": selected_source,
                    "distinct_vec_count_in_selected_pool": distinct_vec_count,
                    "chosen_mid": chosen.site_tuples() if chosen is not None else None,
                    "m1_mids": [m.site_tuples() for m in t1_matches],
                    "m2_mids": [m.site_tuples() for m in t2_matches],
                    "m3_mids": [m.site_tuples() for m in t3_matches],
                }
            )

        if chosen is None:
            return mod_src
        return render_asymmetric_module(ctx, chosen)


def run_ablation(output_path: Path | None = None) -> dict[str, Any]:
    tasks = build_asymmetric_dev_panel()
    shared_tools = AllowedTools(allow_candidate_exec=True)
    shared_budget = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=200, max_total_wire_bits=10_000)

    specs = [
        {
            "name": "incumbent_early_stop_stride25",
            "stop_after_tier1": True,
            "stop_after_tier2": True,
            "max_3site_gc_pairs": 3072,
            "tier3_order": "stride_25",
            "selection_policy": "raw_lowest_tier_midpoint",
            "notes": "Reproduces frozen 9d36cf431 incumbent (early stop T1+T2, 783,360 stride-25 T3, raw midpoint).",
        },
        {
            "name": "early_stop_stride25_dedup_vec",
            "stop_after_tier1": True,
            "stop_after_tier2": True,
            "max_3site_gc_pairs": 3072,
            "tier3_order": "stride_25",
            "selection_policy": "dedup_vec_lowest_tier",
            "notes": "Same early-stop search + dedup matched repairs by distinct 12-input output vector F(r).",
        },
        {
            "name": "early_stop_prefix_dedup_vec",
            "stop_after_tier1": True,
            "stop_after_tier2": True,
            "max_3site_gc_pairs": 3072,
            "tier3_order": "prefix",
            "selection_policy": "dedup_vec_lowest_tier",
            "notes": "Traversal control: prefix Tier-3 order (first 3,072 (g,c) pairs) + dedup F(r).",
        },
        {
            "name": "early_stop_permuted_dedup_vec",
            "stop_after_tier1": True,
            "stop_after_tier2": True,
            "max_3site_gc_pairs": 3072,
            "tier3_order": "permuted",
            "selection_policy": "dedup_vec_lowest_tier",
            "notes": "Traversal control: seeded random permutation of Tier-3 (g,c) pairs + dedup F(r).",
        },
        {
            "name": "cont_past_t2_dedup_vec_pool",
            "stop_after_tier1": True,
            "stop_after_tier2": False,
            "max_3site_gc_pairs": 1440,
            "tier3_order": "stride_25",
            "selection_policy": "dedup_vec_pool_t2_t3",
            "notes": "Early stop T1 only; fixed Tier-3 share (367,200 cands) on all 96 non-T1 cases; dedup F(r) pooling T2+T3.",
        },
        {
            "name": "cont_past_t2_lowest_tier_prec",
            "stop_after_tier1": True,
            "stop_after_tier2": False,
            "max_3site_gc_pairs": 1440,
            "tier3_order": "stride_25",
            "selection_policy": "dedup_vec_lowest_tier",
            "notes": "Horn-A test: continue past T2 on all 96 non-T1 cases (367,200 T3) with strict T2 > T3 precedence.",
        },
        {
            "name": "cont_all128_flat_pool",
            "stop_after_tier1": False,
            "stop_after_tier2": False,
            "max_3site_gc_pairs": 832,
            "tier3_order": "stride_25",
            "selection_policy": "raw_flat_pool_midpoint",
            "notes": "Horn-B test: no early stop on T1 or T2; all 128 cases run T1+T2+T3 (212,160 T3) with raw flat pooling M1+M2+M3.",
        },
    ]

    rx_order = build_label_independent_dispatch_order(len(tasks), DISPATCH_SEED + 17)
    tmap = {t.task_id: t for t in tasks}
    results: dict[str, Any] = {}

    for sp in specs:
        sink: list[dict[str, Any]] = []
        tx = FixedPublicDiagFingerprint20bSender()
        rx = ConfigurableFp20AblationReceiver(
            stop_after_tier1=sp["stop_after_tier1"],
            stop_after_tier2=sp["stop_after_tier2"],
            max_3site_gc_pairs=sp["max_3site_gc_pairs"],
            tier3_order=sp["tier3_order"],
            selection_policy=sp["selection_policy"],
            telemetry_sink=sink,
        )
        # Verify stateless canary cleanly before running main evaluation
        canary = run_stateless_session_canary(
            tx,
            rx,
            target_task=tasks[4],
            history_a=[tasks[0], tasks[1]],
            history_b=[tasks[16], tasks[17]],
            channel=CHANNEL_SYM_5X16_WIRE24B,
            tools=shared_tools,
        )
        sink.clear()

        arm = ArmSpec(
            name=sp["name"],
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=tx,
            receiver=rx,
            tools=shared_tools,
            budget=shared_budget,
            arity_label="5x16_ablation",
            notes=sp["notes"],
        )
        res = evaluate_arm_enforced(
            tasks,
            arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=DISPATCH_SEED,
            shuffle_mode="none",
        )
        row_by_tid = {r["task_id"]: r for r in res["rows"]}
        rec_by_tid: dict[str, dict[str, Any]] = {}
        sink_pos = 0
        for tidx in rx_order:
            tid = tasks[tidx].task_id
            r_row = row_by_tid[tid]
            if r_row["reason"] == "BUDGET_EXHAUSTED_WALL" and r_row["receiver_s"] == 0.0:
                rec_by_tid[tid] = {
                    "buggy_mid": tasks[tidx].buggy_mid.site_tuples(),
                    "target_fp20": -1,
                    "candidates_searched": 0,
                    "tier1_searched": 0,
                    "tier2_searched": 0,
                    "tier3_searched": 0,
                    "stopped_early_tier": "none",
                    "aborted_on_wall_budget": True,
                    "selected_source": "none",
                    "distinct_vec_count_in_selected_pool": 0,
                    "chosen_mid": None,
                    "m1_mids": [],
                    "m2_mids": [],
                    "m3_mids": [],
                }
            else:
                rec_by_tid[tid] = sink[sink_pos]
                sink_pos += 1
        if sink_pos != len(sink):
            raise AssertionError(f"{sp['name']}: consumed {sink_pos} telemetry records out of {len(sink)}")
        # Per-site breakdown
        by_site: dict[str, dict[str, Any]] = {}
        per_case: list[dict[str, Any]] = []
        for s_k in (1, 2, 3):
            sub_rows = [r for r in res["rows"] if tmap[r["task_id"]].site_diff_count == s_k]
            pas = sum(1 for r in sub_rows if r["passed"])
            by_site[f"{s_k}_site"] = {
                "passed": pas,
                "total": len(sub_rows),
                "pass_rate": round(pas / max(1, len(sub_rows)), 4),
            }
        for r in res["rows"]:
            tid = r["task_id"]
            t = tmap[tid]
            rec = rec_by_tid[tid]
            per_case.append(
                {
                    "task_id": tid,
                    "site_diff_count": t.site_diff_count,
                    "passed": bool(r["passed"]),
                    "reason": r["reason"],
                    **rec,
                }
            )

        d = res["primary_trace_disambiguated"]["dev"]
        acct = res["enforced_budget_accounting"]
        tot_cand = sum(c["candidates_searched"] for c in per_case)
        results[sp["name"]] = {
            "config": sp,
            "stateless_canary_passed": canary["stateless_canary_passed"],
            "passed": d["passed"],
            "total": d["total"],
            "pass_rate": d["pass_rate"],
            "by_site_diff_count": by_site,
            "wire_bits_mean": res["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"],
            "budget": acct,
            "total_candidates_searched": tot_cand,
            "mean_candidates_searched": round(tot_cand / len(tasks), 1),
            "per_case": per_case,
        }
        print(
            f"  {sp['name']:32s} wire={res['wire_accounting_from_serialized_bytes']['mean_measured_wire_bits']:4.1f}b "
            f"wall={acct['total_charged_wall_s']:5.2f}s (exh={acct['budget_exhausted_cases']}) "
            f"solved={d['passed']:3d}/128 ({d['pass_rate']*100:5.1f}%) | "
            f"1s:{by_site['1_site']['passed']:2d}/32 2s:{by_site['2_site']['passed']:2d}/32 3s:{by_site['3_site']['passed']:2d}/64 | "
            f"cands={tot_cand:,}"
        )

    payload = {
        "schema": "bits-option-b-asymmetric-search-policy-ablation/v1",
        "family": "asymmetric_context_dev",
        "dispatch_seed": DISPATCH_SEED,
        "permutation_seed": PERMUTATION_SEED,
        "jupiter_reserved": False,
        "gpu_spend_usd": 0.0,
        "holdout_authored": False,
        "arms": results,
    }
    if output_path is not None:
        output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    print("=== ASYMMETRIC DEV SEARCH-POLICY & TRAVERSAL ABLATION (128 tasks, 24 wire bits, 60 s cap) ===")
    out = HERE / "asymmetric_search_policy_ablation_raw.json"
    run_ablation(out)
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
