#!/usr/bin/env python3
"""Frozen Stage II held-out benchmark runner (`rung3-heldout-v1`).

Executes all 32 corpora x 5 arms = 160 isolated jobs using the unchanged
`../run_matched_rung3_screen_v2.py` worker, retains 100% of `.dict.json` and `.cert.json`
artifacts under `stage2-artifacts/`, and emits `stage2-heldout-receipt.json` with:
  - overall 5-arm totals
  - matched deltas (D_nullspace_cover vs every frozen control)
  - nullity-stratified tables (d <= 6 vs d > 6)
  - paired per-repository and per-language breakdowns
  - head-to-head D_nullspace_cover vs B_freq_cover corpus lists
  - explicit pass/fail check against `STAGE2-PASS-CRITERIA.md`
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))

import run_matched_rung3_screen_v2 as v2  # noqa: E402
import score as sc  # noqa: E402
import select_instances as si  # noqa: E402
import verify_independent as vi  # noqa: E402

ARMS = v2.ARMS


def run_frozen_worker_and_verify(
    corpus_id: str,
    programs: list[str],
    arm: str,
    wall_limit_s: float,
    mem_mib: int,
    artifact_dir: Path,
    *,
    rank: int,
    alphabet: int,
    nullity: int,
) -> dict[str, Any]:
    """Invoke the exact unchanged v2 `--worker` subprocess with conservative timeout handling."""
    payload = {
        "corpus_id": corpus_id,
        "programs": programs,
        "arm": arm,
        "wall_limit_s": wall_limit_s,
        "mem_mib": mem_mib,
    }
    hard_timeout = float(wall_limit_s) + 30.0
    try:
        proc = subprocess.run(
            [sys.executable, "-B", str(PARENT / "run_matched_rung3_screen_v2.py"), "--worker"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=hard_timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "corpus_id": corpus_id,
            "arm": arm,
            "alphabet": int(alphabet),
            "rank": int(rank),
            "nullity": int(nullity),
            "wall_seconds": round(hard_timeout, 3),
            "cpu_seconds": round(hard_timeout, 3),
            "peak_rss_bytes": 0,
            "stage2_seconds": 0.0,
            "stage2_meta": {"arm": arm, "timeout_expired": True, "timeout_limit_s": hard_timeout},
            "certified_interval": [int(rank), int(alphabet)],
            "solver_reported_interval": [int(rank), int(alphabet)],
            "certified_lb_source": "block_rank",
            "verified_certified_interval": [int(rank), int(alphabet)],
            "independent_verification": {
                "certificate_checked": False,
                "verified_lower_bound": int(rank),
                "verify_cert_seconds": 0.0,
                "within_hard_caps": True,
                "dictionary_checked": False,
                "verified_upper_bound": int(alphabet),
                "verify_dict_seconds": 0.0,
                "contradiction": False,
            },
            "dict_artifact": None,
            "cert_artifact": None,
            "status": "TIMEOUT",
            "wall_cap_overrun": True,
        }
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
        dict_path.write_text(
            json.dumps({"corpus_id": corpus_id, "arm": arm, "dictionary": dictionary}, indent=2) + "\n",
            encoding="utf-8",
        )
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
    rec["dict_artifact"] = None if dict_path is None else str(dict_path)
    rec["cert_artifact"] = None if cert_path is None else str(cert_path)
    rec["status"] = "CONTRADICTION" if ver["contradiction"] else "OK"
    rec["wall_cap_overrun"] = float(rec["wall_seconds"]) > float(wall_limit_s) + 5.0
    return rec


def _rel_to_here(path_str: str | None) -> str | None:
    if not path_str:
        return None
    p = Path(path_str)
    try:
        return str(p.relative_to(HERE))
    except ValueError:
        return str(p)


def _summarize_subset(cids: list[str], results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for arm in ARMS:
        exact_n = 0
        settled_q = 0
        total_q = 0
        total_wall = 0.0
        total_verify = 0.0
        contradictions = 0
        timeouts = 0
        artifacts_ok = True
        for cid in cids:
            entry = results[cid]
            rec = entry["arms"][arm]
            lb, ub = rec["verified_certified_interval"]
            if rec.get("status") == "TIMEOUT":
                timeouts += 1
            if lb == ub:
                exact_n += 1
                if not rec.get("proof_artifacts_complete", False):
                    artifacts_ok = False
            for k in entry["probes"]:
                total_q += 1
                if k < lb or k >= ub:
                    settled_q += 1
            total_wall += rec["wall_seconds"]
            total_verify += (
                rec["independent_verification"]["verify_cert_seconds"]
                + rec["independent_verification"]["verify_dict_seconds"]
            )
            if rec["independent_verification"]["contradiction"]:
                contradictions += 1
        out[arm] = {
            "corpora_count": len(cids),
            "checked_exact_minima": exact_n,
            "checked_settled_budgets": settled_q,
            "total_budgets": total_q,
            "total_wall_seconds": round(total_wall, 3),
            "total_verify_seconds": round(total_verify, 4),
            "timeouts": timeouts,
            "contradictions": contradictions,
            "exact_proof_artifacts_complete": artifacts_ok,
        }
    return out


def _paired_vs(
    cids: list[str],
    results: dict[str, dict[str, Any]],
    arm_a: str,
    arm_b: str,
) -> dict[str, Any]:
    a_wins_exact: list[dict[str, Any]] = []
    b_wins_exact: list[dict[str, Any]] = []
    tie_exact: list[dict[str, Any]] = []
    a_better_ub: list[dict[str, Any]] = []
    b_better_ub: list[dict[str, Any]] = []

    for cid in cids:
        e = results[cid]
        ra = e["arms"][arm_a]
        rb = e["arms"][arm_b]
        lba, uba = ra["verified_certified_interval"]
        lbb, ubb = rb["verified_certified_interval"]
        exa = lba == uba
        exb = lbb == ubb
        item = {
            "corpus_id": cid,
            "source": e["source"],
            "language": e["language"],
            "nullity": e["nullity"],
            "iv_a": [lba, uba],
            "iv_b": [lbb, ubb],
        }
        if exa and not exb:
            a_wins_exact.append(item)
        elif exb and not exa:
            b_wins_exact.append(item)
        elif exa and exb:
            tie_exact.append(item)
        else:
            if uba < ubb:
                a_better_ub.append(item)
            elif ubb < uba:
                b_better_ub.append(item)

    return {
        "arm_a": arm_a,
        "arm_b": arm_b,
        "a_wins_exact_count": len(a_wins_exact),
        "b_wins_exact_count": len(b_wins_exact),
        "net_exact_diff": len(a_wins_exact) - len(b_wins_exact),
        "tie_exact_count": len(tie_exact),
        "a_better_open_ub_count": len(a_better_ub),
        "b_better_open_ub_count": len(b_better_ub),
        "a_wins_exact": a_wins_exact,
        "b_wins_exact": b_wins_exact,
        "tie_exact": tie_exact,
        "a_better_open_ub": a_better_ub,
        "b_better_open_ub": b_better_ub,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--mem-mib", type=int, default=4096)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--instances", type=Path, default=HERE / "instances-heldout.json")
    parser.add_argument("--output", type=Path, default=HERE / "stage2-heldout-receipt.json")
    parser.add_argument("--artifact-dir", type=Path, default=HERE / "stage2-artifacts")
    parser.add_argument("--progress-log", type=Path, default=None)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    panel = json.loads(args.instances.read_text(encoding="utf-8"))
    corpora_in = panel["corpora"]
    cids = sorted(corpora_in.keys())
    tasks = [(cid, arm) for cid in cids for arm in ARMS]

    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    progress_log = args.progress_log or (args.artifact_dir / "progress.jsonl")

    results: dict[str, dict[str, Any]] = {
        cid: {
            "language": corpora_in[cid]["language"],
            "source": corpora_in[cid]["source"],
            "rank": int(corpora_in[cid]["rank"]),
            "alphabet": int(corpora_in[cid]["alphabet"]),
            "nullity": int(corpora_in[cid]["nullity"]),
            "nullity_stratum": corpora_in[cid]["nullity_stratum"],
            "probes": list(corpora_in[cid]["probes"]),
            "arms": {},
        }
        for cid in cids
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
        f"[stage2-heldout] running {len(cids)} corpora x {len(ARMS)} arms = {len(tasks)} isolated jobs "
        f"(resumed={len(completed_keys)}, remaining={len(remaining_tasks)}, workers={args.workers}, cap={args.seconds}s)",
        flush=True,
    )

    t_all0 = time.perf_counter()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers))
    try:
        futs = {
            pool.submit(
                run_frozen_worker_and_verify,
                cid,
                corpora_in[cid]["programs"],
                arm,
                args.seconds,
                args.mem_mib,
                args.artifact_dir,
                rank=int(corpora_in[cid]["rank"]),
                alphabet=int(corpora_in[cid]["alphabet"]),
                nullity=int(corpora_in[cid]["nullity"]),
            ): (cid, arm)
            for cid, arm in remaining_tasks
        }
        done = len(completed_keys)
        for fut in concurrent.futures.as_completed(futs):
            cid, arm = futs[fut]
            rec = fut.result()
            rec["dict_artifact"] = _rel_to_here(rec.get("dict_artifact"))
            rec["cert_artifact"] = _rel_to_here(rec.get("cert_artifact"))

            lb, ub = rec["verified_certified_interval"]
            dict_ok = bool(rec["dict_artifact"]) and (HERE / rec["dict_artifact"]).is_file()
            if lb > int(rec["rank"]):
                lb_ok = bool(rec["cert_artifact"]) and (HERE / rec["cert_artifact"]).is_file() and rec["independent_verification"]["certificate_checked"]
                lb_kind = "certificate_artifact"
            else:
                alpha_chk, rank_chk = si.block_rank_only(corpora_in[cid]["programs"])
                lb_ok = (lb == rank_chk) and (alpha_chk == int(rec["alphabet"]))
                lb_kind = "block_rank_verified"
            rec["proof_artifacts_complete"] = (dict_ok and lb_ok) if lb == ub else True
            rec["lb_proof_kind"] = lb_kind

            results[cid]["arms"][arm] = rec
            with progress_log.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
            done += 1
            exact_tag = "EXACT" if lb == ub else "open"
            print(
                f"[{done:3d}/{len(tasks)}] {cid:4s} ({corpora_in[cid]['source']:13s} d={corpora_in[cid]['nullity']:2d}) "
                f"{arm:24s} iv={lb:3d}..{ub:3d} ({exact_tag:5s}) wall={rec['wall_seconds']:5.2f}s",
                flush=True,
            )
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)

    summary = _summarize_subset(cids, results)

    # Matched deltas (D_nullspace_cover vs every control, plus C vs B_fixed)
    d_exact = summary["D_nullspace_cover"]["checked_exact_minima"]
    d_set = summary["D_nullspace_cover"]["checked_settled_budgets"]
    matched_deltas = {
        "C_vs_B_fixed_exact": summary["C_ranked_primal"]["checked_exact_minima"] - summary["B_unranked_primal_fixed"]["checked_exact_minima"],
        "C_vs_B_fixed_settled": summary["C_ranked_primal"]["checked_settled_budgets"] - summary["B_unranked_primal_fixed"]["checked_settled_budgets"],
        "D_null_vs_A_exact": d_exact - summary["A_baseline_unrestricted"]["checked_exact_minima"],
        "D_null_vs_A_settled": d_set - summary["A_baseline_unrestricted"]["checked_settled_budgets"],
        "D_null_vs_B_fixed_exact": d_exact - summary["B_unranked_primal_fixed"]["checked_exact_minima"],
        "D_null_vs_B_fixed_settled": d_set - summary["B_unranked_primal_fixed"]["checked_settled_budgets"],
        "D_null_vs_C_ranked_exact": d_exact - summary["C_ranked_primal"]["checked_exact_minima"],
        "D_null_vs_C_ranked_settled": d_set - summary["C_ranked_primal"]["checked_settled_budgets"],
        "D_null_vs_B_freq_exact": d_exact - summary["B_freq_cover"]["checked_exact_minima"],
        "D_null_vs_B_freq_settled": d_set - summary["B_freq_cover"]["checked_settled_budgets"],
    }

    stratified_by_nullity = {
        "d_le_6": _summarize_subset([c for c in cids if results[c]["nullity"] <= 6], results),
        "d_gt_6": _summarize_subset([c for c in cids if results[c]["nullity"] > 6], results),
    }

    by_repo_cids: dict[str, list[str]] = defaultdict(list)
    by_lang_cids: dict[str, list[str]] = defaultdict(list)
    for cid in cids:
        by_repo_cids[results[cid]["source"]].append(cid)
        by_lang_cids[results[cid]["language"]].append(cid)

    by_repository: dict[str, Any] = {}
    repos_with_d_net_win_vs_b_freq = 0
    for repo in sorted(by_repo_cids):
        rcids = by_repo_cids[repo]
        paired = _paired_vs(rcids, results, "D_nullspace_cover", "B_freq_cover")
        if paired["net_exact_diff"] > 0:
            repos_with_d_net_win_vs_b_freq += 1
        by_repository[repo] = {
            "language": results[rcids[0]]["language"],
            "corpora_count": len(rcids),
            "d_le_6_count": sum(1 for c in rcids if results[c]["nullity"] <= 6),
            "d_gt_6_count": sum(1 for c in rcids if results[c]["nullity"] > 6),
            "summary": _summarize_subset(rcids, results),
            "D_vs_B_freq": paired,
        }

    by_language: dict[str, Any] = {}
    for lang in sorted(by_lang_cids):
        lcids = by_lang_cids[lang]
        by_language[lang] = {
            "corpora_count": len(lcids),
            "d_le_6_count": sum(1 for c in lcids if results[c]["nullity"] <= 6),
            "d_gt_6_count": sum(1 for c in lcids if results[c]["nullity"] > 6),
            "summary": _summarize_subset(lcids, results),
            "D_vs_B_freq": _paired_vs(lcids, results, "D_nullspace_cover", "B_freq_cover"),
        }

    head_to_head_d_vs_b_freq = _paired_vs(cids, results, "D_nullspace_cover", "B_freq_cover")
    controls = (
        "A_baseline_unrestricted",
        "B_unranked_primal_fixed",
        "C_ranked_primal",
        "B_freq_cover",
    )
    min_exact_delta = min(d_exact - summary[ctrl]["checked_exact_minima"] for ctrl in controls)
    total_contradictions = sum(summary[arm]["contradictions"] for arm in ARMS)
    all_artifacts_complete = all(summary[arm]["exact_proof_artifacts_complete"] for arm in ARMS)

    stage2_pass_check = {
        "criterion_min_delta_vs_all_controls": 3,
        "observed_min_exact_delta_vs_all_controls": min_exact_delta,
        "criterion_min_repos_with_D_net_win_vs_B_freq": 2,
        "observed_repos_with_D_net_win_vs_B_freq": repos_with_d_net_win_vs_b_freq,
        "total_contradictions": total_contradictions,
        "all_exact_proof_artifacts_complete": all_artifacts_complete,
        "passed": (
            min_exact_delta >= 3
            and repos_with_d_net_win_vs_b_freq >= 2
            and total_contradictions == 0
            and all_artifacts_complete
        ),
    }

    receipt = {
        "schema": "bits-stage2-heldout/v1",
        "panel_schema": panel["schema"],
        "panel_seed": panel["seed"],
        "corpora_count": len(cids),
        "wall_limit_seconds": args.seconds,
        "mem_limit_mib": args.mem_mib,
        "elapsed_total_seconds": round(time.perf_counter() - t_all0, 3),
        "summary": summary,
        "matched_deltas": matched_deltas,
        "stratified_by_nullity": stratified_by_nullity,
        "by_repository": by_repository,
        "by_language": by_language,
        "head_to_head_D_vs_B_freq": head_to_head_d_vs_b_freq,
        "stage2_pass_check": stage2_pass_check,
        "corpora": results,
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    print("\n=== STAGE II SUMMARY ===", flush=True)
    print(json.dumps(summary, indent=2), flush=True)
    print("\n=== MATCHED DELTAS ===", flush=True)
    print(json.dumps(matched_deltas, indent=2), flush=True)
    print("\n=== STAGE II PASS CHECK ===", flush=True)
    print(json.dumps(stage2_pass_check, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
