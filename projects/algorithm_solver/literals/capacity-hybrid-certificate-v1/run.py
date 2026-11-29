#!/usr/bin/env python3
"""Isolated per-corpus, per-arm CPU runner for Rung 2 and Rung 3 comparisons.

Guarantees identical inputs, identical wall-clock limit (`--seconds`, default 60 s),
single-core CPU enforcement (affinity where supported + CPU/wall ratio logging), and
identical memory limit (`--mem-mib`, default 4096 MiB) across every arm.

Arms:
  Rung 2 (standalone tree gating, starting from rank + kernel, charging diagnostic cost):
    - `r2_never_tree`:   rank + singletons only (never runs defect/hybrid tree)
    - `r2_always_tree`:  always runs budgeted hybrid defect tree on every non-saturated corpus
    - `r2_gated_tree`:   runs two-ply subspace diagnostic (billed to corpus clock), then runs
                         tree only per frozen `frozen_gating_rule.json`

  Rung 3 (full shared-baseline solver — IDENTICAL baseline code across all three arms):
    - `r3_baseline_only`:             shared baseline (rank, packing, Lagrangian, HiGHS LP/MILP)
    - `r3_baseline_plus_always_tree`: shared fast baseline -> always tries budgeted hybrid tree ->
                                      gives remaining time to baseline/MILP refinement
    - `r3_baseline_plus_gated_tree`:  shared fast baseline -> charges two-ply subspace diagnostic ->
                                      tries tree only when frozen rule fires -> gives remaining
                                      time to baseline/MILP refinement

Two-interval & O5 discipline:
  - Every arm emits BOTH `certified_interval` (rank, packing, Lemma-2 potentials, verified tree,
    replayed dictionary) AND `solver_reported_interval` (which also includes HiGHS scalar
    `mip_dual_bound` / solver `INFEASIBLE` status; NEVER lifts `certified_lb`).
  - Proof generation and serialization happen INSIDE the corpus wall-clock budget; independent
    verification (`verify_independent.py`) runs separately afterward so `verify_seconds`,
    `canonical_json_bytes`, and `certificate_nodes` are reported independently of search time.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import baseline_common as bc  # noqa: E402
import gating_rule as gr  # noqa: E402
import highs_arm as ha  # noqa: E402
import hybrid  # noqa: E402
import subspace_diagnostic as sd  # noqa: E402
import verify_independent as vi  # noqa: E402

RUNG2_ARMS = ("r2_never_tree", "r2_always_tree", "r2_gated_tree")
RUNG3_ARMS = ("r3_baseline_only", "r3_baseline_plus_always_tree", "r3_baseline_plus_gated_tree")
ALL_ARMS = RUNG2_ARMS + RUNG3_ARMS


def _apply_single_core_and_memory_limits(mem_mib: int) -> dict[str, Any]:
    """Pin process to 1 CPU core (when supported) and apply identical memory cap."""
    affinity_set = False
    if hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {0})
            affinity_set = True
        except OSError:
            affinity_set = False
    mem_bytes = int(mem_mib) * 1024 * 1024
    rlimit_applied = None
    # On Linux RLIMIT_AS caps virtual memory; on macOS RLIMIT_DATA avoids breaking dyld shared cache
    lim_kind = resource.RLIMIT_DATA if platform.system() == "Darwin" else resource.RLIMIT_AS
    try:
        soft, hard = resource.getrlimit(lim_kind)
        target = mem_bytes if hard == resource.RLIM_INFINITY else min(mem_bytes, hard)
        resource.setrlimit(lim_kind, (target, hard))
        rlimit_applied = {"kind": "RLIMIT_DATA" if lim_kind == resource.RLIMIT_DATA else "RLIMIT_AS", "bytes": target}
    except (OSError, ValueError):
        rlimit_applied = None
    return {"affinity_pinned_core0": affinity_set, "rlimit": rlimit_applied}


def _peak_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    # macOS reports ru_maxrss in bytes; Linux reports kilobytes
    return int(usage.ru_maxrss if platform.system() == "Darwin" else usage.ru_maxrss * 1024)


def _solve_one_in_process(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
    rule_path: Path | None,
) -> dict[str, Any]:
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.environ["NUMEXPR_NUM_THREADS"] = "1"

    env_limits = _apply_single_core_and_memory_limits(mem_mib)
    rule = gr.load_frozen_rule(rule_path) if rule_path is not None else gr.load_frozen_rule()

    t_wall0 = time.perf_counter()
    t_cpu0 = time.process_time()
    deadline = t_wall0 + wall_limit_s

    def rem_s() -> float:
        return max(0.0, deadline - time.perf_counter())

    # --- Shared preprocessing (identical across arms) ---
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

    diag_seconds = 0.0
    diag_report: dict[str, Any] | None = None
    gate_decision: dict[str, Any] | None = None
    tree_seconds = 0.0
    tree_meta: dict[str, Any] | None = None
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

    def adopt_dict(cand: list[str] | None) -> None:
        nonlocal best_dict, cert_ub
        if cand is not None and len(cand) < cert_ub:
            if bc.dictionary_spells_blocks(pre["blocks"], cand):
                pruned = bc.prune_dictionary(pre["blocks"], cand)
                if len(pruned) < cert_ub:
                    best_dict = pruned
                    cert_ub = len(pruned)

    # ===================================================================== RUNG 2 ARMS
    if arm in RUNG2_ARMS:
        if arm == "r2_never_tree":
            pass
        elif arm == "r2_always_tree":
            if cert_lb < cert_ub and not pre["saturated"] and rem_s() > 0.1:
                t_tr0 = time.perf_counter()
                ctx = sd.build_shared_defect_context(programs)
                hres = hybrid.solve_hybrid_certificate(
                    programs,
                    pre=pre,
                    ctx=ctx,
                    start_level=0,
                    max_level=3,
                    time_budget_s=rem_s(),
                )
                tree_seconds = round(time.perf_counter() - t_tr0, 6)
                tree_meta = {k: v for k, v in hres.items() if k not in ("certificate", "dictionary", "audit_leaves")}
                adopt_dict(hres.get("dictionary"))
                if hres["certified_lower_bound"] > cert_lb and hres.get("certificate") is not None:
                    adopt_cert_lb(hres["certified_lower_bound"], "hybrid_tree", hres["certificate"])
        elif arm == "r2_gated_tree":
            if cert_lb < cert_ub and not pre["saturated"] and rem_s() > 0.1:
                t_d0 = time.perf_counter()
                ctx = sd.build_shared_defect_context(programs)
                diag_report = sd.run_two_ply_probe(ctx, baseline_certified_lb=cert_lb, baseline_certified_ub=cert_ub)
                gate_decision = gr.decide_tree_action(
                    diag_report,
                    baseline_certified_lb=cert_lb,
                    baseline_certified_ub=cert_ub,
                    rule=rule,
                )
                diag_seconds = round(time.perf_counter() - t_d0, 6)
                action = gate_decision["action"]
                if action in ("TRY_DEEP_TREE", "TRY_LEVEL0_ONLY") and rem_s() > 0.1:
                    t_tr0 = time.perf_counter()
                    hres = hybrid.solve_hybrid_certificate(
                        programs,
                        pre=pre,
                        ctx=ctx,
                        start_level=0,
                        max_level=0 if action == "TRY_LEVEL0_ONLY" else 3,
                        level0_only=(action == "TRY_LEVEL0_ONLY"),
                        time_budget_s=rem_s(),
                    )
                    tree_seconds = round(time.perf_counter() - t_tr0, 6)
                    tree_meta = {k: v for k, v in hres.items() if k not in ("certificate", "dictionary", "audit_leaves")}
                    adopt_dict(hres.get("dictionary"))
                    if hres["certified_lower_bound"] > cert_lb and hres.get("certificate") is not None:
                        adopt_cert_lb(hres["certified_lower_bound"], "hybrid_tree", hres["certificate"])

    # ===================================================================== RUNG 3 ARMS (IDENTICAL SHARED BASELINE)
    elif arm in RUNG3_ARMS:
        global_dual_lb = 0
        global_dual_pots: dict[str, list[int]] | None = None
        last_lam: list[float] | None = None
        highs_arc_cap = 150_000

        # --- Stage 1: Identical fast baseline in ALL THREE Rung 3 arms ---
        if cert_lb < cert_ub and rem_s() > 0.1:
            # 1a. Disjoint-position packing witness (Lemma 2 0/1 potential cert)
            pk = bc.run_packing_bound(pre)
            baseline_phases["packing"] = {
                "lb": pk["certified_lower_bound"],
                "elapsed_s": pk["elapsed_seconds"],
            }
            if pk["certified_lower_bound"] > cert_lb and pk.get("certificate") is not None:
                adopt_cert_lb(pk["certified_lower_bound"], "packing", pk["certificate"])

        if cert_lb < cert_ub and rem_s() > 0.2:
            # 1b. Fast Lagrangian dual (up to 15% of wall budget)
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
            # 1c. Fast HiGHS root LP (exact Lemma-2 integer potentials -> certified LB; skipped on >150k-arc graphs
            # where sparse LP materialization stalls so Lagrangian keeps the budget)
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

        # --- Stage 2: Tree stage (only if corpus still has an open certified gap) ---
        if cert_lb < cert_ub and not pre["saturated"] and rem_s() > 0.2:
            if arm == "r3_baseline_plus_always_tree":
                tree_budget = min(rem_s() * 0.5, wall_limit_s * 0.42)
                t_tr0 = time.perf_counter()
                ctx = sd.build_shared_defect_context(programs)
                hres = hybrid.solve_hybrid_certificate(
                    programs,
                    pre=pre,
                    ctx=ctx,
                    global_dual_lb=global_dual_lb,
                    global_dual_pots=global_dual_pots,
                    start_level=max(0, cert_lb - r),
                    max_level=3,
                    time_budget_s=min(tree_budget, rem_s()),
                )
                tree_seconds = round(time.perf_counter() - t_tr0, 6)
                tree_meta = {k: v for k, v in hres.items() if k not in ("certificate", "dictionary", "audit_leaves")}
                adopt_dict(hres.get("dictionary"))
                if hres["certified_lower_bound"] > cert_lb and hres.get("certificate") is not None:
                    adopt_cert_lb(hres["certified_lower_bound"], "hybrid_tree", hres["certificate"])

            elif arm == "r3_baseline_plus_gated_tree":
                t_d0 = time.perf_counter()
                # Fast pre-check before building defect context: if baseline_lb - r > ceiling, skip in ~0.0ms!
                needed_now = max(0, cert_lb - r)
                if needed_now > int(rule["max_needed_levels_above_rank"]):
                    diag_report = {
                        "alphabet": alpha,
                        "rank": r,
                        "nullity": d,
                        "saturated": False,
                        "baseline_certified_lb": cert_lb,
                        "baseline_certified_ub": cert_ub,
                        "needed_levels_above_rank": needed_now,
                        "skipped_before_fragment_build": True,
                    }
                    gate_decision = gr.decide_tree_action(
                        diag_report,
                        baseline_certified_lb=cert_lb,
                        baseline_certified_ub=cert_ub,
                        rule=rule,
                    )
                    ctx = None
                else:
                    ctx = sd.build_shared_defect_context(programs)
                    diag_report = sd.run_two_ply_probe(ctx, baseline_certified_lb=cert_lb, baseline_certified_ub=cert_ub)
                    gate_decision = gr.decide_tree_action(
                        diag_report,
                        baseline_certified_lb=cert_lb,
                        baseline_certified_ub=cert_ub,
                        rule=rule,
                    )
                diag_seconds = round(time.perf_counter() - t_d0, 6)

                action = gate_decision["action"]
                if ctx is not None and action in ("TRY_DEEP_TREE", "TRY_LEVEL0_ONLY") and rem_s() > 0.2:
                    tree_budget = min(rem_s() * 0.5, wall_limit_s * 0.42) if action == "TRY_DEEP_TREE" else min(rem_s() * 0.25, 5.0)
                    t_tr0 = time.perf_counter()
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
                    tree_seconds = round(time.perf_counter() - t_tr0, 6)
                    tree_meta = {k: v for k, v in hres.items() if k not in ("certificate", "dictionary", "audit_leaves")}
                    adopt_dict(hres.get("dictionary"))
                    if hres["certified_lower_bound"] > cert_lb and hres.get("certificate") is not None:
                        adopt_cert_lb(hres["certified_lower_bound"], "hybrid_tree", hres["certificate"])

        # --- Stage 3: Identical baseline refinement with ALL remaining wall time (all 3 arms!) ---
        if cert_lb < cert_ub and rem_s() > 0.2:
            # Warm-started Lagrangian refinement (gets all remaining time on >150k-arc graphs, or 35% otherwise)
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
            # HiGHS Flow MILP with ALL remaining time (guarded against huge C++ presolve stalls):
            #   - replayed feasible dictionary advances certified_ub!
            #   - scalar mip_dual_bound advances ONLY solver_lb (NEVER certified_lb; O5!)
            mip = ha.run_highs_mip(pre, time_budget_s=max(0.5, rem_s() - 0.5))
            baseline_phases["highs_mip"] = {
                "status": mip["status"],
                "solver_reported_lb": mip["solver_reported_lower_bound"],
                "mip_dual_bound_raw": mip["mip_dual_bound_raw"],
                "mip_node_count": mip["mip_node_count"],
                "elapsed_s": mip["elapsed_seconds"],
            }
            adopt_dict(mip.get("dictionary"))
            adopt_solver_lb(mip.get("solver_reported_lower_bound"), "highs_mip_claimed")
    else:
        raise ValueError(f"Unknown arm: {arm}")

    wall_s = round(time.perf_counter() - t_wall0, 6)
    cpu_s = round(time.process_time() - t_cpu0, 6)
    peak_rss = _peak_rss_bytes()

    # Serialize certificate inside measurement payload (generation already billed to wall_s)
    cert_bytes = 0
    cert_nodes = 0
    cert_sha256 = None
    if best_cert is not None:
        raw_c = json.dumps(best_cert, separators=(",", ":")).encode("utf-8")
        cert_bytes = len(raw_c)
        cert_nodes = len(best_cert["nodes"]) if "nodes" in best_cert else 1
        cert_sha256 = hashlib.sha256(raw_c).hexdigest()

    return {
        "corpus_id": corpus_id,
        "arm": arm,
        "alphabet": alpha,
        "rank": r,
        "nullity": d,
        "saturated": bool(pre["saturated"]),
        "wall_limit_seconds": wall_limit_s,
        "mem_limit_mib": mem_mib,
        "wall_seconds": wall_s,
        "cpu_seconds": cpu_s,
        "cpu_over_wall": round(cpu_s / max(wall_s, 1e-6), 4),
        "peak_rss_bytes": peak_rss,
        "preprocess_seconds": pre["preprocess_seconds"],
        "diagnostic_seconds": diag_seconds,
        "tree_seconds": tree_seconds,
        "diagnostic_report": diag_report,
        "gate_decision": gate_decision,
        "tree_meta": tree_meta,
        "baseline_phases": baseline_phases,
        "certified_interval": [cert_lb, cert_ub],
        "certified_lb_source": cert_lb_source,
        "solver_reported_interval": [solver_lb, cert_ub],
        "solver_lb_source": solver_lb_source,
        "certificate_schema": None if best_cert is None else best_cert.get("schema"),
        "certificate_nodes": cert_nodes,
        "certificate_bytes": cert_bytes,
        "certificate_sha256": cert_sha256,
        "certificate": best_cert,
        "dictionary": best_dict,
        "env_limits": env_limits,
    }


def run_child_one(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
    rule_path: Path | None,
    cert_dir: Path | None,
) -> dict[str, Any]:
    """Run one (corpus, arm) in a fresh isolated child process, then independently verify
    any returned certificate and dictionary OUTSIDE the corpus clock."""
    payload = {
        "corpus_id": corpus_id,
        "programs": programs,
        "arm": arm,
        "wall_limit_s": wall_limit_s,
        "mem_mib": mem_mib,
        "rule_path": None if rule_path is None else str(rule_path),
    }
    hard_timeout = wall_limit_s + 15.0
    t_sub0 = time.perf_counter()
    try:
        proc = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--worker"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=hard_timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        r_fallback = bc.preprocess_corpus(programs)
        return {
            "corpus_id": corpus_id,
            "arm": arm,
            "status": "HARD_TIMEOUT",
            "alphabet": r_fallback["alphabet"],
            "rank": r_fallback["rank"],
            "nullity": r_fallback["nullity"],
            "wall_seconds": round(time.perf_counter() - t_sub0, 3),
            "diagnostic_seconds": 0.0,
            "tree_seconds": 0.0,
            "cpu_over_wall": 0.0,
            "peak_rss_bytes": 0,
            "certified_lb_source": "hard_timeout_fallback",
            "solver_lb_source": "hard_timeout_fallback",
            "certified_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "solver_reported_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "verified_certified_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "verified_solver_reported_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "independent_verification": {"status": "hard_timeout_fallback_to_rank", "verify_seconds": 0.0},
        }

    if proc.returncode != 0 or not proc.stdout.strip():
        r_fallback = bc.preprocess_corpus(programs)
        return {
            "corpus_id": corpus_id,
            "arm": arm,
            "status": "ERROR",
            "error": (proc.stderr or proc.stdout)[-500:],
            "alphabet": r_fallback["alphabet"],
            "rank": r_fallback["rank"],
            "nullity": r_fallback["nullity"],
            "wall_seconds": round(time.perf_counter() - t_sub0, 3),
            "diagnostic_seconds": 0.0,
            "tree_seconds": 0.0,
            "cpu_over_wall": 0.0,
            "peak_rss_bytes": 0,
            "certified_lb_source": "worker_error_fallback",
            "solver_lb_source": "worker_error_fallback",
            "certified_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "solver_reported_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "verified_certified_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "verified_solver_reported_interval": [r_fallback["rank"], r_fallback["alphabet"]],
            "independent_verification": {"status": "worker_error_fallback_to_rank", "verify_seconds": 0.0},
        }

    rec = json.loads(proc.stdout)
    cert = rec.pop("certificate", None)
    dictionary = rec.pop("dictionary", None)

    # --- Separate independent verification pass (zero shared code, reported separately!) ---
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
        if cert_dir is not None:
            cert_dir.mkdir(parents=True, exist_ok=True)
            safe_id = corpus_id.replace("/", "-")
            cpath = cert_dir / f"{safe_id}__{arm}.json"
            cpath.write_text(json.dumps(cert, separators=(",", ":")) + "\n", encoding="utf-8")
            rec["certificate_file"] = cpath.name
        try:
            vres = vi.verify_certificate(programs, cert, enforce_caps=False)
            ver["certificate_valid"] = True
            ver["verify_seconds"] = vres["verify_seconds"]
            ver["within_hard_caps"] = vres["within_hard_caps"]
            ver["certificate_nodes"] = vres["nodes"]
            ver["canonical_json_bytes"] = vres["canonical_json_bytes"]
            if vres["within_hard_caps"]:
                ver["verified_lower_bound"] = max(rec["rank"], int(vres["certified_lower_bound"]))
            else:
                # Over hard caps -> counts as NO proof (falls back to rank)
                ver["cap_rejection"] = True
                ver["verified_lower_bound"] = rec["rank"]
        except Exception as exc:
            ver["certificate_valid"] = False
            ver["certificate_error"] = str(exc)
            ver["verified_lower_bound"] = rec["rank"]

    if dictionary is not None:
        ver["dictionary_checked"] = True
        try:
            dsz = vi.verify_dictionary_w2(programs, dictionary)
            ver["dictionary_valid"] = True
            ver["verified_upper_bound"] = min(rec["alphabet"], int(dsz))
        except Exception as exc:
            ver["dictionary_valid"] = False
            ver["dictionary_error"] = str(exc)

    if ver["verified_lower_bound"] > ver["verified_upper_bound"]:
        ver["contradiction"] = True

    # Authoritative certified interval uses ONLY independently verified evidence!
    rec["verified_certified_interval"] = [ver["verified_lower_bound"], ver["verified_upper_bound"]]
    rec["verified_solver_reported_interval"] = [
        max(ver["verified_lower_bound"], int(rec["solver_reported_interval"][0])),
        ver["verified_upper_bound"],
    ]
    rec["independent_verification"] = ver
    rec["status"] = "CONTRADICTION" if ver["contradiction"] else "OK"
    return rec


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--instances", type=Path, help="Input instances JSON ({'corpora': {id: {'programs': [...]}}})")
    parser.add_argument("--arms", default=",".join(RUNG3_ARMS), help="Comma-separated arms to run")
    parser.add_argument("--seconds", type=float, default=60.0, help="Identical wall-clock limit per (corpus, arm)")
    parser.add_argument("--mem-mib", type=int, default=4096, help="Identical memory limit in MiB per (corpus, arm)")
    parser.add_argument("--rule", type=Path, default=gr.FROZEN_RULE_PATH, help="Frozen Rung 2 gating rule JSON")
    parser.add_argument("--output", type=Path, help="Output measurements JSON")
    parser.add_argument("--cert-dir", type=Path, default=None, help="Directory to retain certificates")
    parser.add_argument("--limit", type=int, default=None, help="Optional max corpora (for dev smoke checks)")
    args = parser.parse_args()

    if args.worker:
        req = json.loads(sys.stdin.read())
        out = _solve_one_in_process(
            corpus_id=req["corpus_id"],
            programs=req["programs"],
            arm=req["arm"],
            wall_limit_s=float(req["wall_limit_s"]),
            mem_mib=int(req["mem_mib"]),
            rule_path=None if req["rule_path"] is None else Path(req["rule_path"]),
        )
        sys.stdout.write(json.dumps(out))
        return 0

    if args.instances is None or args.output is None:
        parser.error("--instances and --output are required")

    arm_list = [a.strip() for a in args.arms.split(",") if a.strip()]
    for a in arm_list:
        if a not in ALL_ARMS:
            parser.error(f"Unknown arm {a!r}; choices: {ALL_ARMS}")

    raw_inst = json.loads(args.instances.read_text(encoding="utf-8"))
    corpora_map = raw_inst.get("corpora", raw_inst)
    items = list(corpora_map.items())
    if args.limit is not None:
        items = items[: args.limit]

    measurements: dict[str, dict[str, Any]] = {}
    contradictions = 0
    for cid, cobj in items:
        progs = cobj["programs"]
        measurements[cid] = {}
        for arm in arm_list:
            rec = run_child_one(
                corpus_id=cid,
                programs=progs,
                arm=arm,
                wall_limit_s=args.seconds,
                mem_mib=args.mem_mib,
                rule_path=args.rule,
                cert_dir=args.cert_dir,
            )
            measurements[cid][arm] = rec
            if rec["status"] == "CONTRADICTION":
                contradictions += 1
            ci = rec["verified_certified_interval"]
            si = rec["verified_solver_reported_interval"]
            vs = rec["independent_verification"]["verify_seconds"]
            print(
                f"{cid:20s} {arm:28s} cert={ci[0]:3d}..{ci[1]:3d} solver={si[0]:3d}..{si[1]:3d} "
                f"wall={rec['wall_seconds']:6.2f}s diag={rec['diagnostic_seconds']:5.3f}s "
                f"verify={vs:5.3f}s ({rec['certified_lb_source']})",
                flush=True,
            )

    bundle = {
        "schema": "bits-rung23-measurements/v1",
        "instances_sha256": hashlib.sha256(args.instances.read_bytes()).hexdigest(),
        "rule_sha256": hashlib.sha256(args.rule.read_bytes()).hexdigest() if args.rule.is_file() else None,
        "arms": arm_list,
        "wall_limit_seconds": args.seconds,
        "mem_limit_mib": args.mem_mib,
        "corpus_count": len(items),
        "contradictions": contradictions,
        "measurements": measurements,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    return 1 if contradictions > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
