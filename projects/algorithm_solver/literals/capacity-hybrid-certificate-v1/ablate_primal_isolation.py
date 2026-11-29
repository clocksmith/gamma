#!/usr/bin/env python3
"""Additive primal-dictionary isolation ablation for Six-Bit (`capacity-hybrid-certificate-v1`).

Does NOT modify any frozen file, `SHA256SUMS-CODE`, `SHA256SUMS-CORPUS`, or frozen
measurement receipts. Runs fresh single-core isolated child subprocesses under the
identical `60 s` wall-clock limit and `4096 MiB` soft memory cap used by `run.py`, with
every constructed dictionary and certificate independently re-verified by
`verify_independent.py`.

Purpose:
  Decompose the frozen Rung 3 gain (`200 -> 212` certified budget questions on the 73-corpus
  fresh panel, all `+12` from newly constructed feasible dictionaries, `0` new lower-bound
  wins) BEFORE crediting defect-tree branching:

  1. `r3_primal_e0_zero_branch`:
     Identical Stage 1 fast baseline + Stage 3 refinement; Stage 2 runs ONLY zero-defect
     `E(0)` primal dictionary construction when `E(0)` has no stuck occurrence (zero
     branching, zero unit propagation, zero proof tree).
  2. `r3_primal_unitprop_zero_branch`:
     Identical Stage 1 + Stage 3; Stage 2 extends `space` ONLY along deterministic forced
     `q == 1` unit-propagation steps (up to 3 steps, zero branching choice `q > 1`, zero
     proof tree), then runs primal dictionary construction if unstuck.
  3. `r3_primal_beam1_dive_no_tree`:
     Identical Stage 1 + Stage 3; Stage 2 runs a single-path deterministic greedy subspace
     dive (`beam = 1`, picking 1 child with minimum remaining stuck occurrences, up to 3
     steps, zero branching/backtracking/proof-tree), then runs primal dictionary
     construction if unstuck.
  4. `r3_gated_tree_dual_only_no_primal`:
     Identical Stage 1 + Stage 3; Stage 2 runs the EXACT frozen `r3_baseline_plus_gated_tree`
     tree search EXCEPT with primal dictionary extraction disabled inside the tree
     (`extract_primal=False`, `adopt_dict` skipped on tree output) so only defect-tree
     branching + dual lower-bound certificates can contribute.

None of Six-Bit's solver evidence transfers to learned communication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import baseline_common as bc  # noqa: E402
import gating_rule as gr  # noqa: E402
import highs_arm as ha  # noqa: E402
import hybrid  # noqa: E402
import score as sc  # noqa: E402
import subspace_diagnostic as sd  # noqa: E402
import verify_independent as vi  # noqa: E402

ABLATION_ARMS = (
    "r3_primal_e0_zero_branch",
    "r3_primal_unitprop_zero_branch",
    "r3_primal_beam1_dive_no_tree",
    "r3_gated_tree_dual_only_no_primal",
)


def _apply_limits(mem_mib: int) -> dict[str, Any]:
    affinity_set = False
    if hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {0})
            affinity_set = True
        except OSError:
            affinity_set = False
    mem_bytes = int(mem_mib) * 1024 * 1024
    rlimit_applied = None
    lim_kind = resource.RLIMIT_DATA if platform.system() == "Darwin" else resource.RLIMIT_AS
    try:
        _, hard = resource.getrlimit(lim_kind)
        target = mem_bytes if hard == resource.RLIM_INFINITY else min(mem_bytes, hard)
        resource.setrlimit(lim_kind, (target, hard))
        rlimit_applied = {
            "kind": "RLIMIT_DATA" if lim_kind == resource.RLIMIT_DATA else "RLIMIT_AS",
            "bytes": target,
        }
    except (OSError, ValueError):
        rlimit_applied = None
    return {"affinity_pinned_core0": affinity_set, "rlimit": rlimit_applied}


def _peak_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return int(usage.ru_maxrss if platform.system() == "Darwin" else usage.ru_maxrss * 1024)


def _solve_ablation_in_process(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
) -> dict[str, Any]:
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.environ["NUMEXPR_NUM_THREADS"] = "1"

    env_limits = _apply_limits(mem_mib)
    rule = gr.load_frozen_rule()

    t_wall0 = time.perf_counter()
    t_cpu0 = time.process_time()
    deadline = t_wall0 + wall_limit_s

    def rem_s() -> float:
        return max(0.0, deadline - time.perf_counter())

    pre = bc.preprocess_corpus(programs)
    r = int(pre["rank"])
    alpha = int(pre["alphabet"])
    d = int(pre["nullity"])

    cert_lb = r
    cert_lb_source = "block_rank"
    best_cert: dict[str, Any] | None = None
    best_dict: list[str] | None = list(pre["singleton_dict"]) if pre["singleton_dict"] is not None else None
    cert_ub = len(best_dict) if best_dict is not None else pre["num_tokens"]
    solver_lb = r
    solver_lb_source = "block_rank"

    stage2_seconds = 0.0
    stage2_meta: dict[str, Any] = {"arm": arm}
    baseline_phases: dict[str, Any] = {}

    def adopt_cert_lb(val: int, source: str, cert_obj: dict[str, Any] | None) -> None:
        nonlocal cert_lb, cert_lb_source, best_cert, solver_lb, solver_lb_source
        if val > cert_lb:
            cert_lb = val
            cert_lb_source = source
            best_cert = cert_obj
        if val > solver_lb:
            solver_lb = val
            solver_lb_source = source

    def adopt_solver_lb(val: int | None, source: str) -> None:
        nonlocal solver_lb, solver_lb_source
        if val is not None and val > solver_lb:
            solver_lb = int(val)
            solver_lb_source = source

    def adopt_dict(cand: list[str] | None) -> bool:
        nonlocal best_dict, cert_ub
        if cand is not None and len(cand) < cert_ub:
            if bc.dictionary_spells_blocks(pre["blocks"], cand):
                pruned = bc.prune_dictionary(pre["blocks"], cand)
                if len(pruned) < cert_ub:
                    best_dict = pruned
                    cert_ub = len(pruned)
                    return True
        return False

    global_dual_lb = 0
    global_dual_pots: dict[str, list[int]] | None = None
    last_lam: list[float] | None = None
    highs_arc_cap = 150_000

    # --- Stage 1: Identical fast baseline (matches run.py verbatim) ---
    if cert_lb < cert_ub and rem_s() > 0.1:
        pk = bc.run_packing_bound(pre)
        baseline_phases["packing"] = {"lb": pk["certified_lower_bound"], "elapsed_s": pk["elapsed_seconds"]}
        if pk["certified_lower_bound"] > cert_lb and pk.get("certificate") is not None:
            adopt_cert_lb(pk["certified_lower_bound"], "packing", pk["certificate"])

    if cert_lb < cert_ub and rem_s() > 0.2:
        lag_t = min(max(1.5, wall_limit_s * 0.15), rem_s())
        lag1 = bc.run_lagrangian_dual(pre, time_budget_s=lag_t, max_iters=250, extract_primal=True)
        last_lam = lag1.get("best_lam")
        baseline_phases["lagrangian_fast"] = {
            "lb": lag1["certified_lower_bound"],
            "iters": lag1["iterations"],
            "elapsed_s": lag1["elapsed_seconds"],
        }
        adopt_dict(lag1.get("dictionary"))
        if lag1["certified_lower_bound"] > global_dual_lb and lag1.get("potentials"):
            global_dual_lb = lag1["certified_lower_bound"]
            global_dual_pots = lag1["potentials"]
        if lag1["certified_lower_bound"] > cert_lb and lag1.get("certificate") is not None:
            adopt_cert_lb(lag1["certified_lower_bound"], "lagrangian_fast", lag1["certificate"])

    if cert_lb < cert_ub and rem_s() > 0.5 and pre["num_arcs"] <= highs_arc_cap:
        lp_t = min(max(1.0, wall_limit_s * 0.15), rem_s())
        lp1 = ha.run_highs_root_lp(pre, time_budget_s=lp_t)
        baseline_phases["highs_root_lp"] = {
            "status": lp1["status"],
            "lb": lp1["certified_lower_bound"],
            "lp_obj": lp1["lp_objective"],
            "elapsed_s": lp1["elapsed_seconds"],
        }
        adopt_dict(lp1.get("dictionary"))
        if lp1["certified_lower_bound"] > global_dual_lb and lp1.get("certificate") is not None:
            global_dual_lb = lp1["certified_lower_bound"]
            global_dual_pots = lp1["certificate"]["potentials"]
        if lp1["certified_lower_bound"] > cert_lb and lp1.get("certificate") is not None:
            adopt_cert_lb(lp1["certified_lower_bound"], "highs_root_lp", lp1["certificate"])

    ub_after_stage1 = cert_ub
    lb_after_stage1 = cert_lb

    # --- Stage 2: Isolated ablation mechanism ---
    if cert_lb < cert_ub and not pre["saturated"] and rem_s() > 0.2:
        t_s2 = time.perf_counter()
        needed_now = max(0, cert_lb - r)

        if arm in (
            "r3_primal_e0_zero_branch",
            "r3_primal_unitprop_zero_branch",
            "r3_primal_beam1_dive_no_tree",
        ):
            if needed_now > int(rule["max_needed_levels_above_rank"]):
                stage2_meta.update({"skipped_needed_above_ceiling": True, "needed_now": needed_now})
            else:
                ctx = sd.build_shared_defect_context(programs)
                if ctx["saturated"] or ctx["fragment_limit_hit"]:
                    stage2_meta["ctx_stopped"] = "saturated" if ctx["saturated"] else "fragment_limit_hit"
                else:
                    space: tuple[tuple[int, tuple[int, ...]], ...] = ()
                    stuck_mask = sd._space_stuck_mask(ctx, space)
                    dive_trace: list[dict[str, Any]] = []
                    max_steps = 0 if arm == "r3_primal_e0_zero_branch" else 3

                    for step_idx in range(max_steps):
                        if stuck_mask == 0 or rem_s() <= 0.2:
                            break
                        bo = sd._best_stuck_occurrence(
                            ctx, space, stuck_mask, max_occurrences_checked=24, max_per_char=3
                        )
                        if bo is None or not bo["spaces"]:
                            break
                        q = len(bo["spaces"])
                        if arm == "r3_primal_unitprop_zero_branch" and q != 1:
                            dive_trace.append({"step": step_idx, "q": q, "stopped": "non_unit_q"})
                            break
                        # Deterministic single-path choice (beam=1; zero branching/backtracking)
                        best_csp = None
                        best_cnt = None
                        best_mask = 0
                        for csp in bo["spaces"]:
                            cm = sd._space_stuck_mask(ctx, csp)
                            cnt = bin(cm).count("1")
                            if best_cnt is None or cnt < best_cnt:
                                best_cnt = cnt
                                best_csp = csp
                                best_mask = cm
                        assert best_csp is not None
                        space = best_csp
                        stuck_mask = best_mask
                        dive_trace.append(
                            {
                                "step": step_idx,
                                "q": q,
                                "forced_unit": (q == 1),
                                "remaining_stuck": int(best_cnt),
                            }
                        )

                    stage2_meta.update(
                        {
                            "final_space_dim": len(space),
                            "final_stuck_count": bin(stuck_mask).count("1"),
                            "dive_trace": dive_trace,
                            "branched": False,
                            "tree_nodes_built": 0,
                        }
                    )
                    if stuck_mask == 0 and rem_s() > 0.2:
                        tok_phis = hybrid._precompute_tok_phis(pre, ctx)
                        mat = np.array(tok_phis, dtype=np.int64).reshape(len(tok_phis), d)
                        p_tids = hybrid._tids_in_space(mat, space, int(ctx["prime"]))
                        primal_budget = min(rem_s() * 0.25, 5.0)
                        lag_p = bc.run_lagrangian_dual(
                            pre,
                            allowed_tids=p_tids,
                            target_refute_t=None,
                            time_budget_s=min(2.0, primal_budget),
                            extract_primal=True,
                        )
                        adopted = adopt_dict(lag_p.get("dictionary"))
                        stage2_meta["primal_dict_size"] = (
                            None if lag_p.get("dictionary") is None else len(lag_p["dictionary"])
                        )
                        stage2_meta["primal_adopted"] = adopted
                        stage2_meta["subspace_tids"] = len(p_tids)

        elif arm == "r3_gated_tree_dual_only_no_primal":
            if needed_now > int(rule["max_needed_levels_above_rank"]):
                stage2_meta.update({"gate_action": "SKIP_TREE", "needed_now": needed_now})
            else:
                ctx = sd.build_shared_defect_context(programs)
                diag_report = sd.run_two_ply_probe(
                    ctx, baseline_certified_lb=cert_lb, baseline_certified_ub=cert_ub
                )
                gate_decision = gr.decide_tree_action(
                    diag_report,
                    baseline_certified_lb=cert_lb,
                    baseline_certified_ub=cert_ub,
                    rule=rule,
                )
                action = gate_decision["action"]
                stage2_meta["gate_action"] = action
                if action in ("TRY_DEEP_TREE", "TRY_LEVEL0_ONLY") and rem_s() > 0.2:
                    tree_budget = (
                        min(rem_s() * 0.5, wall_limit_s * 0.42)
                        if action == "TRY_DEEP_TREE"
                        else min(rem_s() * 0.25, 5.0)
                    )
                    # Disable primal extraction inside hybrid.solve_hybrid_certificate ONLY
                    orig_run_lag = hybrid.run_lagrangian_dual

                    def _dual_only_lag(*a: Any, **kw: Any) -> dict[str, Any]:
                        kw["extract_primal"] = False
                        out_l = orig_run_lag(*a, **kw)
                        out_l = dict(out_l)
                        out_l["dictionary"] = None
                        return out_l

                    hybrid.run_lagrangian_dual = _dual_only_lag
                    try:
                        hres = hybrid.solve_hybrid_certificate(
                            programs,
                            pre=pre,
                            ctx=ctx,
                            global_dual_lb=global_dual_lb,
                            global_dual_pots=global_dual_pots,
                            start_level=max(0, cert_lb - r),
                            max_level=0 if action == "TRY_LEVEL0_ONLY" else 3,
                            level0_only=(action == "TRY_LEVEL0_ONLY"),
                            time_budget_s=min(tree_budget, rem_s()),
                        )
                    finally:
                        hybrid.run_lagrangian_dual = orig_run_lag

                    stage2_meta["tree_stopped_reason"] = hres.get("stopped_reason")
                    stage2_meta["tree_certified_lb"] = hres.get("certified_lower_bound")
                    stage2_meta["tree_nodes"] = hres.get("certificate_nodes", 0)
                    if hres["certified_lower_bound"] > cert_lb and hres.get("certificate") is not None:
                        adopt_cert_lb(hres["certified_lower_bound"], "hybrid_tree_dual_only", hres["certificate"])
        else:
            raise ValueError(f"Unknown ablation arm: {arm}")

        stage2_seconds = round(time.perf_counter() - t_s2, 6)

    ub_after_stage2 = cert_ub
    lb_after_stage2 = cert_lb

    # --- Stage 3: Identical baseline refinement (matches run.py verbatim) ---
    if cert_lb < cert_ub and rem_s() > 0.2:
        lag2_t = rem_s() if pre["num_arcs"] > highs_arc_cap else min(rem_s() * 0.35, 15.0)
        if lag2_t >= 0.2:
            lag2 = bc.run_lagrangian_dual(
                pre,
                time_budget_s=lag2_t,
                max_iters=800,
                extract_primal=True,
                initial_lam=last_lam,
            )
            baseline_phases["lagrangian_refine"] = {
                "lb": lag2["certified_lower_bound"],
                "iters": lag2["iterations"],
                "elapsed_s": lag2["elapsed_seconds"],
            }
            adopt_dict(lag2.get("dictionary"))
            if lag2["certified_lower_bound"] > cert_lb and lag2.get("certificate") is not None:
                adopt_cert_lb(lag2["certified_lower_bound"], "lagrangian_refine", lag2["certificate"])

    if cert_lb < cert_ub and rem_s() > 1.5 and pre["num_arcs"] <= highs_arc_cap:
        mip = ha.run_highs_mip(pre, time_budget_s=max(0.5, rem_s() - 0.5))
        baseline_phases["highs_mip"] = {
            "status": mip["status"],
            "solver_reported_lb": mip["solver_reported_lower_bound"],
            "elapsed_s": mip["elapsed_seconds"],
        }
        adopt_dict(mip.get("dictionary"))
        adopt_solver_lb(mip.get("solver_reported_lower_bound"), "highs_mip_claimed")

    wall_s = round(time.perf_counter() - t_wall0, 6)
    cpu_s = round(time.process_time() - t_cpu0, 6)
    peak_rss = _peak_rss_bytes()

    return {
        "corpus_id": corpus_id,
        "arm": arm,
        "alphabet": alpha,
        "rank": r,
        "nullity": d,
        "wall_limit_seconds": wall_limit_s,
        "mem_limit_mib": mem_mib,
        "wall_seconds": wall_s,
        "cpu_seconds": cpu_s,
        "cpu_over_wall": round(cpu_s / max(wall_s, 1e-6), 4),
        "peak_rss_bytes": peak_rss,
        "stage2_seconds": stage2_seconds,
        "stage2_meta": stage2_meta,
        "interval_after_stage1": [lb_after_stage1, ub_after_stage1],
        "interval_after_stage2": [lb_after_stage2, ub_after_stage2],
        "certified_interval": [cert_lb, cert_ub],
        "certified_lb_source": cert_lb_source,
        "solver_reported_interval": [solver_lb, cert_ub],
        "certificate": best_cert,
        "dictionary": best_dict,
        "env_limits": env_limits,
    }


def run_child_ablation(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
) -> dict[str, Any]:
    payload = {
        "corpus_id": corpus_id,
        "programs": programs,
        "arm": arm,
        "wall_limit_s": wall_limit_s,
        "mem_mib": mem_mib,
    }
    proc = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve()), "--worker"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=wall_limit_s + 15.0,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"Worker failed on {corpus_id}/{arm}: {proc.stderr[-500:]}")

    rec = json.loads(proc.stdout)
    cert = rec.pop("certificate", None)
    dictionary = rec.pop("dictionary", None)

    ver: dict[str, Any] = {
        "certificate_checked": False,
        "certificate_valid": None,
        "verified_lower_bound": rec["rank"],
        "verify_seconds": 0.0,
        "within_hard_caps": True,
        "dictionary_checked": False,
        "dictionary_valid": None,
        "verified_upper_bound": rec["alphabet"],
        "contradiction": False,
    }
    if cert is not None:
        ver["certificate_checked"] = True
        vres = vi.verify_certificate(programs, cert, enforce_caps=False)
        ver["certificate_valid"] = True
        ver["verify_seconds"] = vres["verify_seconds"]
        ver["within_hard_caps"] = vres["within_hard_caps"]
        if vres["within_hard_caps"]:
            ver["verified_lower_bound"] = max(rec["rank"], int(vres["certified_lower_bound"]))

    if dictionary is not None:
        ver["dictionary_checked"] = True
        dsz = vi.verify_dictionary_w2(programs, dictionary)
        ver["dictionary_valid"] = True
        ver["verified_upper_bound"] = min(rec["alphabet"], int(dsz))

    if ver["verified_lower_bound"] > ver["verified_upper_bound"]:
        ver["contradiction"] = True

    rec["verified_certified_interval"] = [ver["verified_lower_bound"], ver["verified_upper_bound"]]
    rec["independent_verification"] = ver
    rec["status"] = "CONTRADICTION" if ver["contradiction"] else "OK"
    return rec


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--mem-mib", type=int, default=4096)
    parser.add_argument("--output", type=Path, default=HERE / "primal-isolation-receipt.json")
    args = parser.parse_args()

    if args.worker:
        req = json.loads(sys.stdin.read())
        out = _solve_ablation_in_process(
            corpus_id=req["corpus_id"],
            programs=req["programs"],
            arm=req["arm"],
            wall_limit_s=float(req["wall_limit_s"]),
            mem_mib=int(req["mem_mib"]),
        )
        sys.stdout.write(json.dumps(out))
        return 0

    hard_meas = json.loads((HERE / "fresh-measurements-hard.json").read_text(encoding="utf-8"))["measurements"]
    ord_meas = json.loads((HERE / "fresh-measurements-ordinary.json").read_text(encoding="utf-8"))["measurements"]
    hard_inst = json.loads((HERE / "instances-hard.json").read_text(encoding="utf-8"))["corpora"]
    ord_inst = json.loads((HERE / "instances-ordinary.json").read_text(encoding="utf-8"))["corpora"]

    all_meas = {**hard_meas, **ord_meas}
    all_inst = {**hard_inst, **ord_inst}
    all_cids = sorted(all_meas.keys())

    # Partition into already-exact under r3_baseline_only (50) vs baseline-open (23)
    exact_cids: list[str] = []
    open_cids: list[str] = []
    for cid in all_cids:
        b_iv = all_meas[cid]["r3_baseline_only"]["verified_certified_interval"]
        if b_iv[0] == b_iv[1]:
            exact_cids.append(cid)
        else:
            open_cids.append(cid)

    # Pre-check which open corpora have needed_now <= 3 (non-SKIP_TREE) and E(0) stuckness
    results: dict[str, dict[str, Any]] = {}
    contradictions = 0

    for cid in open_cids:
        progs = all_inst[cid]["programs"]
        base_rec = all_meas[cid]["r3_baseline_only"]
        gated_rec = all_meas[cid]["r3_baseline_plus_gated_tree"]
        gate_action = (gated_rec.get("gate_decision") or {}).get("action")
        results[cid] = {
            "stratum": "hard" if cid in hard_inst else "ordinary",
            "rank": base_rec["rank"],
            "alphabet": base_rec["alphabet"],
            "probes": sc.canonical_budget_probes(base_rec["rank"], base_rec["alphabet"]),
            "frozen_r3_baseline_only": base_rec["verified_certified_interval"],
            "frozen_r3_baseline_plus_gated_tree": gated_rec["verified_certified_interval"],
            "frozen_gate_action": gate_action,
            "arms": {},
        }

        # Run r3_primal_e0_zero_branch on every non-SKIP_TREE open corpus; SKIP_TREE corpora
        # have cert_lb - r > 3 so all gated/ceiling-respecting arms skip Stage 2 identically.
        if gate_action == "SKIP_TREE":
            for arm in ABLATION_ARMS:
                results[cid]["arms"][arm] = {
                    "inherited_from_frozen_skip_tree": True,
                    "verified_certified_interval": list(gated_rec["verified_certified_interval"]),
                    "wall_seconds": gated_rec["wall_seconds"],
                    "stage2_seconds": 0.0,
                    "stage2_meta": {"skipped_needed_above_ceiling": True, "gate_action": "SKIP_TREE"},
                    "status": "OK",
                }
            print(f"{cid:5s} SKIP_TREE (cert_lb - r > 3): inherited frozen {gated_rec['verified_certified_interval']}", flush=True)
            continue

        # 1. r3_primal_e0_zero_branch
        rec_e0 = run_child_ablation(cid, progs, "r3_primal_e0_zero_branch", args.seconds, args.mem_mib)
        results[cid]["arms"]["r3_primal_e0_zero_branch"] = rec_e0
        e0_stuck = rec_e0["stage2_meta"].get("final_stuck_count", 0)
        if rec_e0["status"] == "CONTRADICTION":
            contradictions += 1
        print(
            f"{cid:5s} r3_primal_e0_zero_branch          cert={rec_e0['verified_certified_interval']} "
            f"wall={rec_e0['wall_seconds']:5.2f}s s2={rec_e0['stage2_seconds']:4.2f}s stuck={e0_stuck}",
            flush=True,
        )

        # 2. r3_primal_unitprop_zero_branch & 3. r3_primal_beam1_dive_no_tree
        # When E(0) has 0 stuck occurrences, all three primal arms execute the identical zero-step E(0) path.
        if e0_stuck == 0:
            for arm in ("r3_primal_unitprop_zero_branch", "r3_primal_beam1_dive_no_tree"):
                cp = dict(rec_e0)
                cp["arm"] = arm
                cp["identical_zero_step_e0_path"] = True
                results[cid]["arms"][arm] = cp
        else:
            for arm in ("r3_primal_unitprop_zero_branch", "r3_primal_beam1_dive_no_tree"):
                rec_p = run_child_ablation(cid, progs, arm, args.seconds, args.mem_mib)
                results[cid]["arms"][arm] = rec_p
                if rec_p["status"] == "CONTRADICTION":
                    contradictions += 1
                print(
                    f"{cid:5s} {arm:33s} cert={rec_p['verified_certified_interval']} "
                    f"wall={rec_p['wall_seconds']:5.2f}s s2={rec_p['stage2_seconds']:4.2f}s "
                    f"steps={len(rec_p['stage2_meta'].get('dive_trace', []))}",
                    flush=True,
                )

        # 4. r3_gated_tree_dual_only_no_primal
        rec_d = run_child_ablation(cid, progs, "r3_gated_tree_dual_only_no_primal", args.seconds, args.mem_mib)
        results[cid]["arms"]["r3_gated_tree_dual_only_no_primal"] = rec_d
        if rec_d["status"] == "CONTRADICTION":
            contradictions += 1
        print(
            f"{cid:5s} r3_gated_tree_dual_only_no_primal cert={rec_d['verified_certified_interval']} "
            f"wall={rec_d['wall_seconds']:5.2f}s s2={rec_d['stage2_seconds']:4.2f}s",
            flush=True,
        )

    # Aggregate full 73-corpus / 225-question scoreboard!
    total_q = sum(
        len(sc.canonical_budget_probes(all_meas[c]["r3_baseline_only"]["rank"], all_meas[c]["r3_baseline_only"]["alphabet"]))
        for c in all_cids
    )
    exact_q_no = 0
    exact_q_yes = 0
    exact_q_tot = 0
    for c in exact_cids:
        rec = all_meas[c]["r3_baseline_only"]
        probes = sc.canonical_budget_probes(rec["rank"], rec["alphabet"])
        t, n, y = sc.settled_questions_for_interval(rec["verified_certified_interval"], probes)
        exact_q_tot += t
        exact_q_no += n
        exact_q_yes += y

    summary_arms: dict[str, Any] = {}
    for label, source in (
        ("r3_baseline_only", "frozen"),
        ("r3_gated_tree_dual_only_no_primal", "ablation"),
        ("r3_primal_e0_zero_branch", "ablation"),
        ("r3_primal_unitprop_zero_branch", "ablation"),
        ("r3_primal_beam1_dive_no_tree", "ablation"),
        ("r3_baseline_plus_gated_tree", "frozen"),
    ):
        s_tot, s_no, s_yes = exact_q_tot, exact_q_no, exact_q_yes
        ex_cnt = len(exact_cids)
        open_wall = 0.0
        for cid in open_cids:
            probes = results[cid]["probes"]
            if source == "frozen":
                iv = all_meas[cid][label]["verified_certified_interval"]
                open_wall += float(all_meas[cid][label]["wall_seconds"])
            else:
                iv = results[cid]["arms"][label]["verified_certified_interval"]
                open_wall += float(results[cid]["arms"][label]["wall_seconds"])
            t, n, y = sc.settled_questions_for_interval(iv, probes)
            s_tot += t
            s_no += n
            s_yes += y
            if iv[0] == iv[1]:
                ex_cnt += 1
        summary_arms[label] = {
            "certified_settled_budget_questions": s_tot,
            "total_budget_questions": total_q,
            "delta_vs_baseline": s_tot - 200,
            "certified_settled_no": s_no,
            "certified_settled_yes": s_yes,
            "certified_exact_minima": ex_cnt,
            "open_corpora_wall_seconds": round(open_wall, 3),
        }

    receipt = {
        "schema": "bits-sixbit-primal-isolation/v1",
        "panel_corpora": len(all_cids),
        "baseline_already_exact_corpora": len(exact_cids),
        "baseline_open_corpora_tested": len(open_cids),
        "wall_limit_seconds": args.seconds,
        "mem_limit_mib": args.mem_mib,
        "contradictions": contradictions,
        "sha256_code_manifest": hashlib.sha256((HERE / "SHA256SUMS-CODE").read_bytes()).hexdigest(),
        "sha256_corpus_manifest": hashlib.sha256((HERE / "SHA256SUMS-CORPUS").read_bytes()).hexdigest(),
        "summary_73_corpora_225_questions": summary_arms,
        "per_open_corpus": results,
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("\n=== 73-CORPUS / 225-QUESTION PRIMAL ISOLATION SUMMARY ===", flush=True)
    for k, v in summary_arms.items():
        print(
            f"  {k:36s}: {v['certified_settled_budget_questions']:3d}/{v['total_budget_questions']} "
            f"(+{v['delta_vs_baseline']:2d}) [NO={v['certified_settled_no']:2d}, YES={v['certified_settled_yes']:3d}] "
            f"exact={v['certified_exact_minima']:2d}/73 open_wall={v['open_corpora_wall_seconds']:6.1f}s",
            flush=True,
        )
    return 1 if contradictions > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
