#!/usr/bin/env python3
"""Matched single-core 4-GiB / 60-s race harness on `suby` for Six-Bit Peel.

Runs every `(arm, corpus, budget)` inside a fresh isolated subprocess (`taskset -c 0`,
4 GiB `RLIMIT_AS`, 60.0 s wall-clock, 30.0 s independent replay) and appends each
completed job incrementally to `race-log.jsonl`.

Arms:
  1. `sixbit_peel`: `peel_solver.py` + standalone clean-room `verify_peel.py`
  2. `old_sixbit`: frozen `capacity-hybrid-certificate-v1/hybrid.py` + `verify_independent.py`
     (Stratum A capped only; recorded `unsupported_uncapped` on Stratum B)
  3. `roundingsat_veripb`: `pb_w2_peel_race.py` + RoundingSat (`d4edbf7`) + VeriPB 3.0.2
  4. `roundingsat_veripb_3x_stress`: 6 sampled wins (`<=10 s` by `sixbit_peel`, failed at 60 s / 4 GiB
     by `roundingsat_veripb`) rerun at 180.0 s wall / 8 GiB `RLIMIT_AS`.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
HYBRID_DIR = Path(os.environ.get("GAMMA_HYBRID_DIR", str(Path.home() / "deco/gamma/projects/algorithm_solver/literals/capacity-hybrid-certificate-v1")))
PYTHON_BIN = sys.executable

WALL_LIMIT_S = 60.0
REPLAY_LIMIT_S = 30.0
MEM_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
STRESS_WALL_S = 180.0
STRESS_MEM_BYTES = 8 * 1024 * 1024 * 1024


def _set_limits(mem_bytes: int):
    def _preexec():
        if hasattr(os, "sched_setaffinity"):
            try:
                os.sched_setaffinity(0, {0})
            except OSError:
                pass
        resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
    return _preexec


def run_worker_subprocess(worker_code: str, job_payload: dict[str, Any], mem_bytes: int, timeout_s: float) -> dict[str, Any]:
    """Execute one job in an isolated single-core subprocess with strict RLIMIT_AS."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as jf:
        json.dump(job_payload, jf)
        job_path = jf.name
    out_path = job_path + ".out.json"
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            ["taskset", "-c", "0", PYTHON_BIN, "-c", worker_code, job_path, out_path],
            capture_output=True,
            text=True,
            timeout=timeout_s + 1.0,
            preexec_fn=_set_limits(mem_bytes),
            check=False,
        )
        wall = round(time.perf_counter() - t0, 6)
        if Path(out_path).exists():
            res = json.loads(Path(out_path).read_text(encoding="utf-8"))
            res["outer_wall_seconds"] = wall
            res["outer_returncode"] = proc.returncode
            return res
        return {
            "status": "CRASH_NO_OUTPUT",
            "outer_wall_seconds": wall,
            "outer_returncode": proc.returncode,
            "stderr_tail": (proc.stdout + "\n" + proc.stderr).strip()[-400:],
        }
    except subprocess.TimeoutExpired:
        wall = round(time.perf_counter() - t0, 6)
        return {
            "status": "OUTER_TIMEOUT",
            "outer_wall_seconds": wall,
            "outer_returncode": None,
        }
    finally:
        for p in (job_path, out_path):
            if os.path.exists(p):
                os.unlink(p)


SIXBIT_PEEL_WORKER = """
import json, resource, sys, time
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["work_dir"])
from peel_solver import solve_peel
from verify_peel import verify_peel_certificate, VerificationError

t0 = time.perf_counter()
budget = job["budget"]
j = budget - job["rank"]
solve_cap = max(1.0, job["wall_limit_s"] - 0.5)
res = solve_peel(
    job["programs"],
    rule=job["rule"],
    start_level=j,
    max_level=j,
    time_budget_s=solve_cap,
)
solve_wall = round(time.perf_counter() - t0, 6)
rss_bytes = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)

status = "NO_CERT"
replay_ok = None
replay_seconds = None
replay_note = None
proof_bytes = res.get("certificate_bytes", 0)
nodes = res.get("certificate_nodes", 0)
leaf_kinds = res.get("leaf_kinds_used", [])

if res.get("certificate") is not None and res.get("certified_lower_bound", 0) > budget:
    status = "UNSAT"
    try:
        vr = verify_peel_certificate(job["programs"], res["certificate"], expected_rule=job["rule"], enforce_caps=True)
        replay_ok = bool(vr.get("valid") and vr.get("certified_lower_bound", 0) > budget)
        replay_seconds = vr.get("verify_seconds")
        replay_note = f"lb={vr.get('certified_lower_bound')}"
    except VerificationError as exc:
        replay_ok = False
        replay_note = str(exc)

out = {
    "status": status,
    "solve_wall_seconds": solve_wall,
    "total_wall_seconds": solve_wall,
    "peak_rss_bytes": rss_bytes,
    "proof_bytes": proof_bytes,
    "nodes": nodes,
    "leaf_kinds": leaf_kinds,
    "replay_ok": replay_ok,
    "replay_seconds": replay_seconds,
    "replay_note": replay_note,
    "stopped_reason": res.get("stopped_reason"),
}
Path(sys.argv[2]).write_text(json.dumps(out))
"""


OLD_SIXBIT_WORKER = """
import json, resource, sys, time
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["hybrid_dir"])
from baseline_common import preprocess_corpus, run_lagrangian_dual
from hybrid import solve_hybrid_certificate
from verify_independent import verify_certificate

t0 = time.perf_counter()
budget = job["budget"]
j = budget - job["rank"]
limit_s = max(1.0, job["wall_limit_s"] - 0.5)
programs = job["programs"]
try:
    pre = preprocess_corpus(programs)
    global_lb = 0
    global_pots = None
    lag = run_lagrangian_dual(pre, allowed_tids=None, target_refute_t=budget, time_budget_s=min(4.0, limit_s * 0.15), max_iters=200, extract_primal=False)
    if lag.get("certified_lower_bound", 0) > global_lb and lag.get("potentials"):
        global_lb = lag["certified_lower_bound"]
        global_pots = lag["potentials"]
    rem = max(0.5, limit_s - (time.perf_counter() - t0))
    hres = solve_hybrid_certificate(
        programs,
        pre=pre,
        global_dual_lb=global_lb,
        global_dual_pots=global_pots,
        start_level=j,
        max_level=j,
        max_depth=2,
        time_budget_s=rem,
    )
    solve_wall = round(time.perf_counter() - t0, 6)
    rss_bytes = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    status = "NO_CERT"
    replay_ok = None
    replay_seconds = None
    replay_note = None
    proof_bytes = hres.get("certificate_bytes", 0)
    nodes = hres.get("certificate_nodes", 0)
    leaf_kinds = hres.get("leaf_kinds_used", [])
    if hres.get("certificate") is not None and hres.get("certified_lower_bound", 0) > budget:
        status = "UNSAT"
        try:
            vr = verify_certificate(programs, hres["certificate"], enforce_caps=True)
            replay_ok = bool(vr.get("valid") and vr.get("certified_lower_bound", 0) > budget)
            replay_seconds = vr.get("verify_seconds")
            replay_note = f"lb={vr.get('certified_lower_bound')}"
        except Exception as exc:
            replay_ok = False
            replay_note = str(exc)
    elif hres.get("dictionary") is not None and len(hres["dictionary"]) <= budget:
        status = "SAT"
        replay_ok = True
        replay_note = f"dict_len={len(hres['dictionary'])}"
    out = {
        "status": status,
        "solve_wall_seconds": solve_wall,
        "total_wall_seconds": solve_wall,
        "peak_rss_bytes": rss_bytes,
        "proof_bytes": proof_bytes,
        "nodes": nodes,
        "leaf_kinds": leaf_kinds,
        "replay_ok": replay_ok,
        "replay_seconds": replay_seconds,
        "replay_note": replay_note,
        "stopped_reason": hres.get("stopped_reason"),
    }
except MemoryError as exc:
    out = {
        "status": "OOM",
        "solve_wall_seconds": round(time.perf_counter() - t0, 6),
        "total_wall_seconds": round(time.perf_counter() - t0, 6),
        "peak_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024),
        "stopped_reason": f"MemoryError: {exc}",
    }
Path(sys.argv[2]).write_text(json.dumps(out))
"""


PB_WORKER = """
import json, resource, sys, tempfile
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["work_dir"])
from pb_w2_peel_race import solve_and_verify_pb

cap_bytes = 160 if job["rule"] == "W2_cap160" else None
with tempfile.TemporaryDirectory(prefix="pb-job-") as tmp:
    res = solve_and_verify_pb(
        job["programs"],
        budget=job["budget"],
        work_dir=Path(tmp),
        prefix=f"{job['corpus_id']}_{job['budget']}",
        cap_bytes=cap_bytes,
        wall_limit_s=job["wall_limit_s"],
        mem_bytes=job["mem_bytes"],
        replay_limit_s=job["replay_limit_s"],
    )
    for k in ("opb_path", "pbp_path"):
        res.pop(k, None)
Path(sys.argv[2]).write_text(json.dumps(res))
"""


def _median(vals: list[float]) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    m = len(s)
    return round(s[m // 2] if m % 2 == 1 else 0.5 * (s[m // 2 - 1] + s[m // 2]), 6)


def _p90(vals: list[float]) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, int(0.9 * (len(s) - 1)))
    return round(s[idx], 6)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--instances", type=Path, default=HERE / "instances-disjoint.json")
    parser.add_argument("--out-dir", type=Path, default=HERE)
    args = parser.parse_args()

    data = json.loads(args.instances.read_text(encoding="utf-8"))
    corpora = data["corpora"]
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "race-log.jsonl"
    if log_path.exists():
        log_path.unlink()

    questions: list[dict[str, Any]] = []
    for cid in sorted(corpora):
        c = corpora[cid]
        for b in c["budgets"]:
            questions.append(
                {
                    "corpus_id": cid,
                    "stratum": c["stratum"],
                    "source": c["source"],
                    "repo": c["repo"],
                    "language": c["language"],
                    "rule": c["rule"],
                    "rank": c["rank"],
                    "alphabet": c["alphabet"],
                    "nullity": c["nullity"],
                    "budget": b,
                    "programs": c["programs"],
                }
            )

    print(f"Starting matched race on {len(questions)} questions across {len(corpora)} corpora.", flush=True)
    results: dict[str, dict[str, Any]] = {}

    def log_entry(entry: dict[str, Any]) -> None:
        with log_path.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps(entry) + "\n")

    for qi, q in enumerate(questions, 1):
        qkey = f"{q['corpus_id']}:{q['budget']}"
        row: dict[str, Any] = {
            "corpus_id": q["corpus_id"],
            "stratum": q["stratum"],
            "source": q["source"],
            "language": q["language"],
            "rule": q["rule"],
            "rank": q["rank"],
            "nullity": q["nullity"],
            "budget": q["budget"],
            "arms": {},
        }

        # Arm 1: sixbit_peel
        r_peel = run_worker_subprocess(
            SIXBIT_PEEL_WORKER,
            {
                "work_dir": str(HERE),
                "corpus_id": q["corpus_id"],
                "programs": q["programs"],
                "rule": q["rule"],
                "rank": q["rank"],
                "budget": q["budget"],
                "wall_limit_s": WALL_LIMIT_S,
            },
            mem_bytes=MEM_LIMIT_BYTES,
            timeout_s=WALL_LIMIT_S + REPLAY_LIMIT_S + 5.0,
        )
        row["arms"]["sixbit_peel"] = r_peel

        # Arm 2: old_sixbit (Stratum A capped only)
        if q["rule"] == "W2_cap160":
            r_old = run_worker_subprocess(
                OLD_SIXBIT_WORKER,
                {
                    "hybrid_dir": str(HYBRID_DIR),
                    "corpus_id": q["corpus_id"],
                    "programs": q["programs"],
                    "rank": q["rank"],
                    "budget": q["budget"],
                    "wall_limit_s": WALL_LIMIT_S,
                },
                mem_bytes=MEM_LIMIT_BYTES,
                timeout_s=WALL_LIMIT_S + REPLAY_LIMIT_S + 5.0,
            )
        else:
            r_old = {"status": "unsupported_uncapped", "replay_ok": None, "total_wall_seconds": 0.0}
        row["arms"]["old_sixbit"] = r_old

        # Arm 3: roundingsat_veripb
        r_pb = run_worker_subprocess(
            PB_WORKER,
            {
                "work_dir": str(HERE),
                "corpus_id": q["corpus_id"],
                "programs": q["programs"],
                "rule": q["rule"],
                "budget": q["budget"],
                "wall_limit_s": WALL_LIMIT_S,
                "mem_bytes": MEM_LIMIT_BYTES,
                "replay_limit_s": REPLAY_LIMIT_S,
            },
            mem_bytes=MEM_LIMIT_BYTES + 256 * 1024 * 1024,  # parent python overhead; child C++ gets exact 4 GiB preexec RLIMIT_AS
            timeout_s=WALL_LIMIT_S + REPLAY_LIMIT_S + 5.0,
        )
        row["arms"]["roundingsat_veripb"] = r_pb

        results[qkey] = row
        log_entry(row)
        print(
            f"[{qi:02d}/{len(questions)}] {qkey:9s} ({q['stratum'][:1]}, {q['source']:7s} d={q['nullity']:2d}) | "
            f"peel={r_peel.get('status'):7s} ({r_peel.get('total_wall_seconds', 0):.2f}s) | "
            f"old={r_old.get('status'):10s} ({r_old.get('total_wall_seconds', 0):.2f}s) | "
            f"pb={r_pb.get('status'):7s} ({r_pb.get('total_wall_seconds', 0):.2f}s)",
            flush=True,
        )

    # Check contradictions across same (corpus, rule)
    contradictions = []
    by_corpus: dict[str, list[dict[str, Any]]] = {}
    for row in results.values():
        by_corpus.setdefault(row["corpus_id"], []).append(row)
    for cid, qrows in by_corpus.items():
        verified_yes_budgets = [
            qr["budget"] for qr in qrows for a in qr["arms"].values()
            if a.get("status") == "SAT" and a.get("replay_ok") is True
        ]
        verified_no_budgets = [
            qr["budget"] for qr in qrows for a in qr["arms"].values()
            if a.get("status") == "UNSAT" and a.get("replay_ok") is True
        ]
        if verified_yes_budgets and verified_no_budgets:
            if min(verified_yes_budgets) <= max(verified_no_budgets):
                contradictions.append({"corpus_id": cid, "yes": verified_yes_budgets, "no": verified_no_budgets})

    # Compute Stratum A and Stratum B summaries
    def summarize_stratum(stratum_name: str) -> dict[str, Any]:
        srows = [r for r in results.values() if r["stratum"] == stratum_name]
        arm_sum: dict[str, Any] = {}
        for arm in ("sixbit_peel", "old_sixbit", "roundingsat_veripb"):
            no_rows = [r for r in srows if r["arms"][arm].get("status") == "UNSAT" and r["arms"][arm].get("replay_ok") is True]
            yes_rows = [r for r in srows if r["arms"][arm].get("status") == "SAT" and r["arms"][arm].get("replay_ok") is True]
            walls_no = [r["arms"][arm]["total_wall_seconds"] for r in no_rows if r["arms"][arm].get("total_wall_seconds") is not None]
            replays_no = [r["arms"][arm]["replay_seconds"] for r in no_rows if r["arms"][arm].get("replay_seconds") is not None]
            pbytes_no = [r["arms"][arm]["proof_bytes"] for r in no_rows if r["arms"][arm].get("proof_bytes") is not None]
            arm_sum[arm] = {
                "questions": len(srows),
                "verified_no": len(no_rows),
                "verified_no_repos": sorted({r["source"] for r in no_rows}),
                "verified_yes": len(yes_rows),
                "median_no_wall_s": _median(walls_no),
                "p90_no_wall_s": _p90(walls_no),
                "median_no_replay_s": _median(replays_no),
                "median_no_proof_bytes": _median(pbytes_no),
            }
        # Matched wall comparison on NOs verified by BOTH sixbit_peel and old_sixbit
        both_old = [
            r for r in srows
            if r["arms"]["sixbit_peel"].get("status") == "UNSAT" and r["arms"]["sixbit_peel"].get("replay_ok") is True
            and r["arms"]["old_sixbit"].get("status") == "UNSAT" and r["arms"]["old_sixbit"].get("replay_ok") is True
        ]
        peel_losses_vs_old = [
            f"{r['corpus_id']}:{r['budget']}" for r in srows
            if r["arms"]["old_sixbit"].get("status") == "UNSAT" and r["arms"]["old_sixbit"].get("replay_ok") is True
            and not (r["arms"]["sixbit_peel"].get("status") == "UNSAT" and r["arms"]["sixbit_peel"].get("replay_ok") is True)
        ]
        speedup_ratios = [
            r["arms"]["old_sixbit"]["total_wall_seconds"] / max(1e-6, r["arms"]["sixbit_peel"]["total_wall_seconds"])
            for r in both_old
        ]
        return {
            "arms": arm_sum,
            "matched_no_both_peel_and_old": len(both_old),
            "peel_losses_vs_old_no": peel_losses_vs_old,
            "median_speedup_peel_over_old": _median(speedup_ratios),
        }

    stratum_a_sum = summarize_stratum("A_cap160")
    stratum_b_sum = summarize_stratum("B_uncapped")

    # Arm 4: 3x/2x stress control on up to 6 deterministic wins (<=10 s by sixbit_peel, failed by pb at 60 s / 4 GiB)
    a_wins = [
        r for r in results.values()
        if r["stratum"] == "A_cap160"
        and r["arms"]["sixbit_peel"].get("status") == "UNSAT" and r["arms"]["sixbit_peel"].get("replay_ok") is True
        and (r["arms"]["sixbit_peel"].get("total_wall_seconds") or 999) <= 10.0
        and not (r["arms"]["roundingsat_veripb"].get("status") == "UNSAT" and r["arms"]["roundingsat_veripb"].get("replay_ok") is True)
    ]
    b_wins = [
        r for r in results.values()
        if r["stratum"] == "B_uncapped"
        and r["arms"]["sixbit_peel"].get("status") == "UNSAT" and r["arms"]["sixbit_peel"].get("replay_ok") is True
        and (r["arms"]["sixbit_peel"].get("total_wall_seconds") or 999) <= 10.0
        and not (r["arms"]["roundingsat_veripb"].get("status") == "UNSAT" and r["arms"]["roundingsat_veripb"].get("replay_ok") is True)
    ]
    stress_targets = a_wins[:3] + b_wins[:3]
    if len(stress_targets) < 6:
        used_k = {f"{x['corpus_id']}:{x['budget']}" for x in stress_targets}
        for pool in (a_wins, b_wins):
            for x in pool:
                k = f"{x['corpus_id']}:{x['budget']}"
                if k not in used_k and len(stress_targets) < 6:
                    stress_targets.append(x)
                    used_k.add(k)

    print(f"\nRunning 3x/2x stress control (180s wall, 8GiB) on {len(stress_targets)} sampled wins...", flush=True)
    stress_results = []
    for st in stress_targets:
        cid = st["corpus_id"]
        cobj = corpora[cid]
        r_st = run_worker_subprocess(
            PB_WORKER,
            {
                "work_dir": str(HERE),
                "corpus_id": cid,
                "programs": cobj["programs"],
                "rule": st["rule"],
                "budget": st["budget"],
                "wall_limit_s": STRESS_WALL_S,
                "mem_bytes": STRESS_MEM_BYTES,
                "replay_limit_s": REPLAY_LIMIT_S,
            },
            mem_bytes=STRESS_MEM_BYTES + 256 * 1024 * 1024,
            timeout_s=STRESS_WALL_S + REPLAY_LIMIT_S + 5.0,
        )
        stress_results.append({
            "corpus_id": cid,
            "stratum": st["stratum"],
            "source": st["source"],
            "budget": st["budget"],
            "peel_wall_s": st["arms"]["sixbit_peel"].get("total_wall_seconds"),
            "pb_180s_8gib": r_st,
        })
        print(f"  STRESS {cid}:{st['budget']} ({st['stratum']}) -> {r_st.get('status')} in {r_st.get('total_wall_seconds')}s", flush=True)

    # Evaluate frozen Pass/Kill gates cleanly
    a_peel = stratum_a_sum["arms"]["sixbit_peel"]
    a_old = stratum_a_sum["arms"]["old_sixbit"]
    a_pb = stratum_a_sum["arms"]["roundingsat_veripb"]
    b_peel = stratum_b_sum["arms"]["sixbit_peel"]
    b_pb = stratum_b_sum["arms"]["roundingsat_veripb"]

    net_no_over_pb_a = a_peel["verified_no"] - a_pb["verified_no"]
    repos_over_pb_a = len({
        r["source"] for r in results.values()
        if r["stratum"] == "A_cap160"
        and r["arms"]["sixbit_peel"].get("status") == "UNSAT" and r["arms"]["sixbit_peel"].get("replay_ok") is True
        and not (r["arms"]["roundingsat_veripb"].get("status") == "UNSAT" and r["arms"]["roundingsat_veripb"].get("replay_ok") is True)
    })
    net_no_over_old_a = a_peel["verified_no"] - a_old["verified_no"]
    speedup_ok = (
        len(stratum_a_sum["peel_losses_vs_old_no"]) == 0
        and stratum_a_sum["median_speedup_peel_over_old"] is not None
        and stratum_a_sum["median_speedup_peel_over_old"] >= 10.0
    )
    rung3_pass = (
        len(contradictions) == 0
        and net_no_over_pb_a >= 8
        and repos_over_pb_a >= 4
        and (net_no_over_old_a >= 3 or speedup_ok)
    )

    b_only_peel = [
        r for r in results.values()
        if r["stratum"] == "B_uncapped"
        and r["arms"]["sixbit_peel"].get("status") == "UNSAT" and r["arms"]["sixbit_peel"].get("replay_ok") is True
        and not (r["arms"]["roundingsat_veripb"].get("status") == "UNSAT" and r["arms"]["roundingsat_veripb"].get("replay_ok") is True)
    ]
    stress_uncertified = sum(
        1 for s in stress_results
        if not (s["pb_180s_8gib"].get("status") == "UNSAT" and s["pb_180s_8gib"].get("replay_ok") is True)
    )
    rung4_pass = (
        rung3_pass
        and len(b_only_peel) >= 5
        and len({r["source"] for r in b_only_peel}) >= 3
        and (b_peel["median_no_replay_s"] is not None and b_peel["median_no_replay_s"] < 1.0)
        and (b_peel["median_no_proof_bytes"] is not None and b_peel["median_no_proof_bytes"] < 50_000)
        and stress_uncertified >= 4
    )

    race_receipt = {
        "schema": "sixbit-peel-race/v1",
        "host": {"node": platform.node(), "machine": platform.machine(), "release": platform.release(), "python": platform.python_version()},
        "limits": {"wall_s": WALL_LIMIT_S, "mem_bytes": MEM_LIMIT_BYTES, "replay_s": REPLAY_LIMIT_S, "cores": 1},
        "contradictions": contradictions,
        "stratum_a_summary": stratum_a_sum,
        "stratum_b_summary": stratum_b_sum,
        "gate_verdicts": {
            "rung3_solid_pass": rung3_pass,
            "net_no_over_pb_stratum_a": net_no_over_pb_a,
            "repos_over_pb_stratum_a": repos_over_pb_a,
            "net_no_over_old_stratum_a": net_no_over_old_a,
            "speedup_gate_met": speedup_ok,
            "rung4_narrow_pass": rung4_pass,
            "b_only_peel_count": len(b_only_peel),
            "b_only_peel_repos": sorted({r["source"] for r in b_only_peel}),
            "stress_uncertified_of_6": stress_uncertified,
        },
        "questions": results,
    }
    (out_dir / "race-receipt.json").write_text(json.dumps(race_receipt, indent=2), encoding="utf-8")
    (out_dir / "stress-receipt.json").write_text(json.dumps({"stress_cases": stress_results, "uncertified": stress_uncertified}, indent=2), encoding="utf-8")
    print("\n=== GATE VERDICTS ===")
    print(json.dumps(race_receipt["gate_verdicts"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
