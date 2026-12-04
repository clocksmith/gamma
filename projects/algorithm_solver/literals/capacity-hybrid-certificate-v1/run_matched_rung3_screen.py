#!/usr/bin/env python3
"""Matched-pair Rung 3 screen (`C vs B` and `D vs A`) with 100% witness & certificate retention.

Additive script in `capacity-hybrid-certificate-v1/`. Does NOT modify any frozen file in
`SHA256SUMS-CODE` or `SHA256SUMS-CORPUS`.

Matched pairs (per `PREREGISTRATION-RUNG3-RUNG4.md`):
  - C (`ranked_primal`) vs B (`unranked_primal`): isolates mandatory-cut rank subspace
    filtering inside the exact same Lagrangian primal dictionary search.
  - D (`subspace_milp`) vs A (`baseline_unrestricted`): isolates mandatory-cut rank subspace
    variable restriction inside the exact same HiGHS Flow MILP formulation.
    Soundness: D supplies YES witnesses ONLY (never adopts a dual bound from restricted MILP).

Every YES dictionary and every NO certificate is saved to disk during the timed run and
independently verified by `verify_independent.py`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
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
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import baseline_common as bc  # noqa: E402
import gating_rule as gr  # noqa: E402
import highs_arm as ha  # noqa: E402
import hybrid  # noqa: E402
import score as sc  # noqa: E402
import subspace_diagnostic as sd  # noqa: E402
import verify_independent as vi  # noqa: E402

ARMS = (
    "A_baseline_unrestricted",
    "B_unranked_primal",
    "C_ranked_primal",
    "D_subspace_milp",
)


def _apply_limits(mem_mib: int) -> dict[str, Any]:
    mem_bytes = int(mem_mib) * 1024 * 1024
    rlimit_applied = None
    lim_kind = resource.RLIMIT_DATA if platform.system() == "Darwin" else resource.RLIMIT_AS
    try:
        _, hard = resource.getrlimit(lim_kind)
        target = mem_bytes if hard == resource.RLIM_INFINITY else min(mem_bytes, hard)
        resource.setrlimit(lim_kind, (target, hard))
        rlimit_applied = {"kind": "RLIMIT_DATA" if lim_kind == resource.RLIMIT_DATA else "RLIMIT_AS", "bytes": target}
    except (OSError, ValueError):
        rlimit_applied = None
    return {"rlimit": rlimit_applied}


def _peak_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return int(usage.ru_maxrss if platform.system() == "Darwin" else usage.ru_maxrss * 1024)


def run_highs_mip_restricted(
    pre: dict[str, Any],
    allowed_tids: set[int] | list[int],
    *,
    time_budget_s: float = 20.0,
    arc_cap: int = 150_000,
) -> dict[str, Any]:
    """HiGHS Flow MILP restricted to `allowed_tids`. Supplies YES witnesses ONLY (never NO)."""
    t0 = time.perf_counter()
    allowed_set = set(int(t) for t in allowed_tids)
    blocks = pre["blocks"]
    id_to_tok = pre["id_to_tok"]
    arc_meta = pre["arc_meta"]

    # Filter arcs and re-index active tokens
    sub_arcs: list[tuple[int, int, int, int]] = []
    old_to_new: dict[int, int] = {}
    new_to_tok: list[str] = []
    for bi, i, j, tid in arc_meta:
        if tid in allowed_set:
            ntid = old_to_new.get(tid)
            if ntid is None:
                ntid = len(new_to_tok)
                old_to_new[tid] = ntid
                new_to_tok.append(id_to_tok[tid])
            sub_arcs.append((bi, i, j, ntid))

    num_t = len(new_to_tok)
    num_a = len(sub_arcs)
    if num_a == 0 or num_t == 0:
        return {"status": "empty", "dictionary": None, "num_tokens": num_t, "num_arcs": num_a, "elapsed_seconds": round(time.perf_counter() - t0, 6)}
    if num_a > arc_cap:
        return {"status": "skipped_arc_cap", "dictionary": None, "num_tokens": num_t, "num_arcs": num_a, "elapsed_seconds": round(time.perf_counter() - t0, 6)}

    offsets: list[int] = []
    nodes = 0
    for b in blocks:
        offsets.append(nodes)
        nodes += len(b) + 1

    r_eq: list[int] = []
    c_eq: list[int] = []
    v_eq: list[float] = []
    b_eq = np.zeros(nodes, dtype=np.float64)
    for bi, b in enumerate(blocks):
        b_eq[offsets[bi]] = 1.0
        b_eq[offsets[bi] + len(b)] = -1.0
    for a_idx, (bi, i, j, _ntid) in enumerate(sub_arcs):
        r_eq.append(offsets[bi] + i)
        r_eq.append(offsets[bi] + j)
        c_eq.append(num_t + a_idx)
        c_eq.append(num_t + a_idx)
        v_eq.append(1.0)
        v_eq.append(-1.0)
    A_eq = coo_matrix((v_eq, (r_eq, c_eq)), shape=(nodes, num_t + num_a)).tocsr()

    r_ub = np.repeat(np.arange(num_a, dtype=np.int32), 2)
    c_ub = np.empty(2 * num_a, dtype=np.int32)
    c_ub[0::2] = num_t + np.arange(num_a, dtype=np.int32)
    c_ub[1::2] = [ntid for _, _, _, ntid in sub_arcs]
    v_ub = np.tile(np.array([1.0, -1.0], dtype=np.float64), num_a)
    A_ub = coo_matrix((v_ub, (r_ub, c_ub)), shape=(num_a, num_t + num_a)).tocsr()
    b_ub = np.zeros(num_a, dtype=np.float64)
    cost = np.r_[np.ones(num_t, dtype=np.float64), np.zeros(num_a, dtype=np.float64)]

    rem = time_budget_s - (time.perf_counter() - t0)
    if rem <= 0.05:
        return {"status": "setup-timeout", "dictionary": None, "num_tokens": num_t, "num_arcs": num_a, "elapsed_seconds": round(time.perf_counter() - t0, 6)}

    integrality = np.r_[np.ones(num_t, dtype=np.int8), np.zeros(num_a, dtype=np.int8)]
    A_all = vstack([A_eq, A_ub], format="csc")
    lb_all = np.r_[b_eq, np.full(num_a, -np.inf, dtype=np.float64)]
    ub_all = np.r_[b_eq, b_ub]

    res = milp(
        c=cost,
        integrality=integrality,
        bounds=Bounds(0.0, 1.0),
        constraints=LinearConstraint(A_all, lb_all, ub_all),
        options={"time_limit": rem, "mip_rel_gap": 0.0},
    )

    primal_dict: list[str] | None = None
    if res.x is not None:
        chosen = [new_to_tok[tid] for tid in range(num_t) if res.x[tid] > 0.5]
        if chosen and bc.dictionary_spells_blocks(blocks, chosen):
            primal_dict = bc.prune_dictionary(blocks, chosen)

    return {
        "status": f"status_{res.status}",
        "dictionary": primal_dict,
        "num_tokens": num_t,
        "num_arcs": num_a,
        "elapsed_seconds": round(time.perf_counter() - t0, 6),
    }


def _compute_subspace_tids(
    programs: list[str],
    pre: dict[str, Any],
    d: int,
    rem_s_fn,
    max_steps: int = 3,
) -> tuple[list[int] | None, dict[str, Any]]:
    ctx = sd.build_shared_defect_context(programs)
    if ctx["saturated"] or ctx["fragment_limit_hit"]:
        return None, {"ctx_stopped": "saturated" if ctx["saturated"] else "fragment_limit_hit"}

    space: tuple[tuple[int, tuple[int, ...]], ...] = ()
    stuck_mask = sd._space_stuck_mask(ctx, space)
    dive_trace: list[dict[str, Any]] = []
    for step_idx in range(max_steps):
        if stuck_mask == 0 or rem_s_fn() <= 0.2:
            break
        bo = sd._best_stuck_occurrence(ctx, space, stuck_mask, max_occurrences_checked=24, max_per_char=3)
        if bo is None or not bo["spaces"]:
            break
        q = len(bo["spaces"])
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
        dive_trace.append({"step": step_idx, "q": q, "remaining_stuck": int(best_cnt)})

    meta: dict[str, Any] = {
        "final_space_dim": len(space),
        "final_stuck_count": bin(stuck_mask).count("1"),
        "dive_trace": dive_trace,
    }
    if stuck_mask != 0 or rem_s_fn() <= 0.2:
        return None, meta

    tok_phis = hybrid._precompute_tok_phis(pre, ctx)
    mat = np.array(tok_phis, dtype=np.int64).reshape(len(tok_phis), d)
    p_tids = hybrid._tids_in_space(mat, space, int(ctx["prime"]))
    meta["subspace_tids"] = len(p_tids)
    meta["total_tids"] = int(pre["num_tokens"])
    return p_tids, meta


def _solve_in_process(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
) -> dict[str, Any]:
    for env_k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[env_k] = "1"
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
    solver_lb = r
    best_cert: dict[str, Any] | None = None
    best_dict: list[str] | None = list(pre["singleton_dict"]) if pre["singleton_dict"] is not None else None
    cert_ub = len(best_dict) if best_dict is not None else pre["num_tokens"]

    stage2_seconds = 0.0
    stage2_meta: dict[str, Any] = {"arm": arm}
    last_lam: list[float] | None = None
    highs_arc_cap = 150_000

    def adopt_cert_lb(val: int, source: str, cert_obj: dict[str, Any] | None) -> None:
        nonlocal cert_lb, cert_lb_source, best_cert, solver_lb
        if val > cert_lb:
            cert_lb = val
            cert_lb_source = source
            best_cert = cert_obj
        if val > solver_lb:
            solver_lb = val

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

    # --- Stage 1: Identical fast baseline ---
    if cert_lb < cert_ub and rem_s() > 0.1:
        pk = bc.run_packing_bound(pre)
        if pk["certified_lower_bound"] > cert_lb and pk.get("certificate") is not None:
            adopt_cert_lb(pk["certified_lower_bound"], "packing", pk["certificate"])

    if cert_lb < cert_ub and rem_s() > 0.2:
        lag1 = bc.run_lagrangian_dual(pre, time_budget_s=min(max(1.5, wall_limit_s * 0.15), rem_s()), max_iters=250, extract_primal=True)
        last_lam = lag1.get("best_lam")
        adopt_dict(lag1.get("dictionary"))
        if lag1["certified_lower_bound"] > cert_lb and lag1.get("certificate") is not None:
            adopt_cert_lb(lag1["certified_lower_bound"], "lagrangian_fast", lag1["certificate"])

    if cert_lb < cert_ub and rem_s() > 0.5 and pre["num_arcs"] <= highs_arc_cap:
        lp1 = ha.run_highs_root_lp(pre, time_budget_s=min(max(1.0, wall_limit_s * 0.15), rem_s()))
        adopt_dict(lp1.get("dictionary"))
        if lp1["certified_lower_bound"] > cert_lb and lp1.get("certificate") is not None:
            adopt_cert_lb(lp1["certified_lower_bound"], "highs_root_lp", lp1["certificate"])

    # --- Stage 2: Matched arm mechanism ---
    if cert_lb < cert_ub and not pre["saturated"] and rem_s() > 0.2:
        t_s2 = time.perf_counter()
        needed_now = max(0, cert_lb - r)

        if arm == "A_baseline_unrestricted":
            stage2_meta["skipped"] = "baseline"
        elif arm == "B_unranked_primal":
            # Exact same Lagrangian primal dictionary search as C, with rank filter removed (allowed_tids=None)
            primal_budget = min(rem_s() * 0.25, 5.0)
            lag_u = bc.run_lagrangian_dual(
                pre,
                allowed_tids=None,
                target_refute_t=None,
                time_budget_s=min(2.0, primal_budget),
                extract_primal=True,
            )
            adopted = adopt_dict(lag_u.get("dictionary"))
            stage2_meta["primal_dict_size"] = None if lag_u.get("dictionary") is None else len(lag_u["dictionary"])
            stage2_meta["primal_adopted"] = adopted
        elif arm == "C_ranked_primal":
            if needed_now > int(rule["max_needed_levels_above_rank"]):
                stage2_meta["skipped_needed_above_ceiling"] = True
            else:
                p_tids, sub_meta = _compute_subspace_tids(programs, pre, d, rem_s, max_steps=3)
                stage2_meta.update(sub_meta)
                if p_tids is not None and rem_s() > 0.2:
                    primal_budget = min(rem_s() * 0.25, 5.0)
                    lag_p = bc.run_lagrangian_dual(
                        pre,
                        allowed_tids=p_tids,
                        target_refute_t=None,
                        time_budget_s=min(2.0, primal_budget),
                        extract_primal=True,
                    )
                    adopted = adopt_dict(lag_p.get("dictionary"))
                    stage2_meta["primal_dict_size"] = None if lag_p.get("dictionary") is None else len(lag_p["dictionary"])
                    stage2_meta["primal_adopted"] = adopted
        elif arm == "D_subspace_milp":
            if needed_now > int(rule["max_needed_levels_above_rank"]):
                stage2_meta["skipped_needed_above_ceiling"] = True
            else:
                p_tids, sub_meta = _compute_subspace_tids(programs, pre, d, rem_s, max_steps=3)
                stage2_meta.update(sub_meta)
                if p_tids is not None and rem_s() > 0.5:
                    mip_sub = run_highs_mip_restricted(pre, p_tids, time_budget_s=min(rem_s() * 0.45, 20.0), arc_cap=highs_arc_cap)
                    # Soundness: YES witness ONLY, never adopt dual bound from restricted MILP
                    adopted = adopt_dict(mip_sub.get("dictionary"))
                    stage2_meta["subspace_mip"] = {
                        "status": mip_sub["status"],
                        "num_tokens": mip_sub["num_tokens"],
                        "num_arcs": mip_sub["num_arcs"],
                        "elapsed_s": mip_sub["elapsed_seconds"],
                        "primal_adopted": adopted,
                    }
        else:
            raise ValueError(f"Unknown arm: {arm}")
        stage2_seconds = round(time.perf_counter() - t_s2, 6)

    # --- Stage 3: Identical baseline refinement ---
    if cert_lb < cert_ub and rem_s() > 0.2:
        lag2_t = rem_s() if pre["num_arcs"] > highs_arc_cap else min(rem_s() * 0.35, 15.0)
        if lag2_t >= 0.2:
            lag2 = bc.run_lagrangian_dual(pre, time_budget_s=lag2_t, max_iters=800, extract_primal=True, initial_lam=last_lam)
            adopt_dict(lag2.get("dictionary"))
            if lag2["certified_lower_bound"] > cert_lb and lag2.get("certificate") is not None:
                adopt_cert_lb(lag2["certified_lower_bound"], "lagrangian_refine", lag2["certificate"])

    if cert_lb < cert_ub and rem_s() > 1.5 and pre["num_arcs"] <= highs_arc_cap:
        mip = ha.run_highs_mip(pre, time_budget_s=max(0.5, rem_s() - 0.5))
        adopt_dict(mip.get("dictionary"))
        slb = mip.get("solver_reported_lower_bound")
        if slb is not None and int(slb) > solver_lb:
            solver_lb = int(slb)

    wall_s = round(time.perf_counter() - t_wall0, 6)
    cpu_s = round(time.process_time() - t_cpu0, 6)
    return {
        "corpus_id": corpus_id,
        "arm": arm,
        "alphabet": alpha,
        "rank": r,
        "nullity": d,
        "wall_seconds": wall_s,
        "cpu_seconds": cpu_s,
        "peak_rss_bytes": _peak_rss_bytes(),
        "stage2_seconds": stage2_seconds,
        "stage2_meta": stage2_meta,
        "certified_interval": [cert_lb, cert_ub],
        "solver_reported_interval": [solver_lb, cert_ub],
        "certified_lb_source": cert_lb_source,
        "certificate": best_cert,
        "dictionary": best_dict,
        "env_limits": env_limits,
    }


def run_child_and_verify(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
    artifact_dir: Path,
) -> dict[str, Any]:
    payload = {"corpus_id": corpus_id, "programs": programs, "arm": arm, "wall_limit_s": wall_limit_s, "mem_mib": mem_mib}
    proc = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve()), "--worker"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=wall_limit_s + 120.0,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"Worker failed on {corpus_id}/{arm}: {proc.stderr[-500:]}")

    rec = json.loads(proc.stdout)
    cert = rec.pop("certificate", None)
    dictionary = rec.pop("dictionary", None)

    arm_dir = artifact_dir / arm
    arm_dir.mkdir(parents=True, exist_ok=True)
    dict_path = None
    cert_path = None
    if dictionary is not None:
        dict_path = arm_dir / f"{corpus_id}.dict.json"
        dict_path.write_text(json.dumps({"corpus_id": corpus_id, "arm": arm, "dictionary": dictionary}, indent=2) + "\n", encoding="utf-8")
    if cert is not None:
        cert_path = arm_dir / f"{corpus_id}.cert.json"
        cert_path.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")

    ver: dict[str, Any] = {
        "certificate_checked": False,
        "verified_lower_bound": rec["rank"],
        "verify_cert_seconds": 0.0,
        "within_hard_caps": True,
        "dictionary_checked": False,
        "verified_upper_bound": rec["alphabet"],
        "verify_dict_seconds": 0.0,
        "contradiction": False,
    }
    if cert is not None:
        ver["certificate_checked"] = True
        vres = vi.verify_certificate(programs, cert, enforce_caps=False)
        ver["verify_cert_seconds"] = vres["verify_seconds"]
        ver["within_hard_caps"] = vres["within_hard_caps"]
        if vres["within_hard_caps"]:
            ver["verified_lower_bound"] = max(rec["rank"], int(vres["certified_lower_bound"]))

    if dictionary is not None:
        t_dv = time.perf_counter()
        dsz = vi.verify_dictionary_w2(programs, dictionary)
        ver["dictionary_checked"] = True
        ver["verify_dict_seconds"] = round(time.perf_counter() - t_dv, 6)
        ver["verified_upper_bound"] = min(rec["alphabet"], int(dsz))

    if ver["verified_lower_bound"] > ver["verified_upper_bound"]:
        ver["contradiction"] = True

    rec["verified_certified_interval"] = [ver["verified_lower_bound"], ver["verified_upper_bound"]]
    rec["independent_verification"] = ver
    rec["dict_artifact"] = None if dict_path is None else str(dict_path.relative_to(HERE))
    rec["cert_artifact"] = None if cert_path is None else str(cert_path.relative_to(HERE))
    rec["status"] = "CONTRADICTION" if ver["contradiction"] else "OK"
    return rec


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--mem-mib", type=int, default=4096)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--cids", type=str, default="", help="Optional comma-separated corpus IDs subset")
    parser.add_argument("--output", type=Path, default=HERE / "matched-rung3-screen-receipt.json")
    parser.add_argument("--artifact-dir", type=Path, default=HERE / "matched-screen-artifacts")
    parser.add_argument(
        "--progress-log",
        type=Path,
        default=None,
        help="Incremental JSONL checkpoint file (default: <artifact-dir>/progress.jsonl)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing progress log, skipping completed (corpus_id, arm) jobs",
    )
    args = parser.parse_args()

    if args.worker:
        req = json.loads(sys.stdin.read())
        out = _solve_in_process(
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

    open_cids = sorted(
        cid for cid, m in all_meas.items()
        if m["r3_baseline_only"]["verified_certified_interval"][0] != m["r3_baseline_only"]["verified_certified_interval"][1]
    )
    if args.cids.strip():
        wanted = {c.strip() for c in args.cids.split(",") if c.strip()}
        open_cids = [c for c in open_cids if c in wanted]

    tasks = [(cid, arm) for cid in open_cids for arm in ARMS]
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    progress_log = args.progress_log or (args.artifact_dir / "progress.jsonl")

    results: dict[str, dict[str, Any]] = {
        cid: {
            "stratum": "hard" if cid in hard_inst else "ordinary",
            "rank": all_meas[cid]["r3_baseline_only"]["rank"],
            "alphabet": all_meas[cid]["r3_baseline_only"]["alphabet"],
            "probes": sc.canonical_budget_probes(all_meas[cid]["r3_baseline_only"]["rank"], all_meas[cid]["r3_baseline_only"]["alphabet"]),
            "arms": {},
        }
        for cid in open_cids
    }

    completed_keys: set[tuple[str, str]] = set()
    if args.resume and progress_log.exists():
        for raw_line in progress_log.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            cid = rec.get("corpus_id")
            arm = rec.get("arm")
            if cid in results and arm in ARMS:
                results[cid]["arms"][arm] = rec
                completed_keys.add((cid, arm))
    elif not args.resume and progress_log.exists():
        progress_log.unlink()

    remaining_tasks = [(cid, arm) for cid, arm in tasks if (cid, arm) not in completed_keys]
    print(
        f"[matched-screen] running {len(open_cids)} corpora x {len(ARMS)} arms = {len(tasks)} isolated jobs "
        f"(resumed={len(completed_keys)}, remaining={len(remaining_tasks)}, workers={args.workers}, cap={args.seconds}s)",
        flush=True,
    )

    t_all0 = time.perf_counter()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers))
    try:
        futs = {
            pool.submit(run_child_and_verify, cid, all_inst[cid]["programs"], arm, args.seconds, args.mem_mib, args.artifact_dir): (cid, arm)
            for cid, arm in remaining_tasks
        }
        done = len(completed_keys)
        for fut in concurrent.futures.as_completed(futs):
            cid, arm = futs[fut]
            try:
                rec = fut.result()
            except BaseException as exc:
                print(f"[matched-screen] ERROR on {cid} {arm}: {exc}", file=sys.stderr, flush=True)
                raise
            results[cid]["arms"][arm] = rec
            with progress_log.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
            done += 1
            iv = rec["verified_certified_interval"]
            exact_tag = "EXACT" if iv[0] == iv[1] else "open"
            print(f"[{done:2d}/{len(tasks)}] {cid:4s} {arm:24s} iv={iv[0]:3d}..{iv[1]:3d} ({exact_tag:5s}) wall={rec['wall_seconds']:5.2f}s", flush=True)
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)

    summary: dict[str, Any] = {}
    for arm in ARMS:
        exact_n = 0
        settled_q = 0
        total_q = 0
        total_wall = 0.0
        total_verify = 0.0
        contradictions = 0
        for cid in open_cids:
            entry = results[cid]
            rec = entry["arms"][arm]
            lb, ub = rec["verified_certified_interval"]
            if lb == ub:
                exact_n += 1
            for k in entry["probes"]:
                total_q += 1
                if k < lb or k >= ub:
                    settled_q += 1
            total_wall += rec["wall_seconds"]
            total_verify += rec["independent_verification"]["verify_cert_seconds"] + rec["independent_verification"]["verify_dict_seconds"]
            if rec["independent_verification"]["contradiction"]:
                contradictions += 1
        summary[arm] = {
            "checked_exact_minima": exact_n,
            "checked_settled_budgets": settled_q,
            "total_budgets": total_q,
            "total_wall_seconds": round(total_wall, 3),
            "total_verify_seconds": round(total_verify, 4),
            "contradictions": contradictions,
        }

    receipt = {
        "schema": "bits-matched-rung3-screen/v1",
        "corpora_count": len(open_cids),
        "wall_limit_seconds": args.seconds,
        "mem_limit_mib": args.mem_mib,
        "elapsed_total_seconds": round(time.perf_counter() - t_all0, 3),
        "summary": summary,
        "matched_deltas": {
            "C_vs_B_exact": summary["C_ranked_primal"]["checked_exact_minima"] - summary["B_unranked_primal"]["checked_exact_minima"],
            "C_vs_B_settled": summary["C_ranked_primal"]["checked_settled_budgets"] - summary["B_unranked_primal"]["checked_settled_budgets"],
            "D_vs_A_exact": summary["D_subspace_milp"]["checked_exact_minima"] - summary["A_baseline_unrestricted"]["checked_exact_minima"],
            "D_vs_A_settled": summary["D_subspace_milp"]["checked_settled_budgets"] - summary["A_baseline_unrestricted"]["checked_settled_budgets"],
        },
        "corpora": results,
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("\n=== SUMMARY ===", flush=True)
    print(json.dumps(receipt["summary"], indent=2), flush=True)
    print("\n=== MATCHED DELTAS ===", flush=True)
    print(json.dumps(receipt["matched_deltas"], indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
