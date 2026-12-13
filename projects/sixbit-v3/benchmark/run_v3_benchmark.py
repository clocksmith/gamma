#!/usr/bin/env python3
"""Six-Bit v3 Prospective Rung 3 Benchmark Runner (Jupiter high-memory cgroup harness).

Runs under identical cgroup v2 limits (40 GiB RAM, 1 pinned core, 300 s wall) for all arms:
  - sixbit-v3-lean  (sixbit_v3_solver.py + Lean 4 sixbit-lean-check)
  - roundingsat     (blind OPB + RoundingSat opt + VeriPB 3.0.2)
  - cgss            (blind WCNF + certified CGSS wce + VeriPB 2.3.0)
  - roundingsat-nolog (proof-free control; claims only)

Resumable: skips any `(arm, set, group, rule, budget)` already present in `records.jsonl`.

Usage:
  python3 run_v3_benchmark.py --questions-dir <dir> --out-dir <dir> \
      --arms sixbit-v3-lean,roundingsat,cgss,roundingsat-nolog \
      --workers 2 --cores 0,2 --wall 300 --mem-gib 40
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3_ROOT = HERE.parent
GAMMA_ROOT = V3_ROOT.parent.parent
V2_HARNESS = GAMMA_ROOT / "projects/sixbit-v2/harness"
sys.path.insert(0, str(V2_HARNESS))
from limits import run_limited  # noqa: E402

LOCK = Path("/run/media/x/models/doe-gpu-timing.lock")
WRITE_LOCK = threading.Lock()


def host_state() -> dict:
    load = open("/proc/loadavg").read().split()[:3] if Path("/proc/loadavg").exists() else []
    lock = {"path": str(LOCK), "exists": LOCK.exists()}
    if LOCK.exists():
        lock["held"] = subprocess.run(["flock", "-n", str(LOCK), "true"]).returncode != 0
    return {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "loadavg": load, "gpu_timing_lock": lock}


def run_one_job(job: dict, core: int, out_dir: Path, wall_s: float, mem_bytes: int, py_bin: str) -> dict:
    q_path = Path(job["question"])
    q = json.loads(q_path.read_text(encoding="utf-8"))
    arm = job["arm"]
    tag = job["tag"]
    jd = out_dir / "jobs" / tag
    jd.mkdir(parents=True, exist_ok=True)

    rec = {
        "tag": tag,
        "arm": arm,
        "set": q.get("set", "V3_HOLDOUT"),
        "group": q["group"],
        "package": q.get("package"),
        "rule": q["rule"],
        "budget": int(q["budget"]),
        "rank": q.get("rank"),
        "alphabet": q.get("alphabet"),
        "nullity": q.get("nullity"),
        "core": core,
        "wall_limit_s": wall_s,
        "mem_limit_bytes": mem_bytes,
    }

    if arm == "sixbit-v3-lean":
        s_cmd = [py_bin, "-B", str(V3_ROOT / "solver/sixbit_v3_solver.py"), str(q_path), str(jd),
                 "--timeout", f"{wall_s - 2.0:.1f}"]
        s = run_limited(s_cmd, core=core, wall_s=wall_s, mem_bytes=mem_bytes)
        rec.update(solve_wall_s=s["wall_s"], solve_peak_rss=s["peak_rss_bytes"],
                   solve_exit=s["exit"], solve_killed=s["killed"])
        if (jd / "answer.json").exists():
            c_cmd = [py_bin, "-B", str(HERE / "check_sixbit_v3_lean.py"), str(q_path), str(jd)]
            c = run_limited(c_cmd, core=core, wall_s=wall_s, mem_bytes=mem_bytes)
            try:
                cj = json.loads((c["stdout"] or "").strip().splitlines()[-1])
            except Exception:
                cj = {"accepted": False, "error": "no checker output", "stderr": c["stderr_tail"]}
            rec.update(
                answer=cj.get("answer"),
                evidence=cj.get("evidence"),
                accepted=bool(cj.get("accepted")),
                claim=bool(cj.get("claim")),
                check_wall_s=c["wall_s"],
                check_peak_rss=c["peak_rss_bytes"],
                check_killed=c["killed"],
                check=cj,
            )
        else:
            rec.update(answer=None, accepted=False, claim=False, check_wall_s=0.0)
    elif arm == "wmaxcdcl-pl":
        s_cmd = [py_bin, "-B", str(HERE / "wmaxcdcl_arm.py"), str(q_path), str(jd),
                 "--wall", f"{wall_s:.1f}"]
        s = run_limited(s_cmd, core=core, wall_s=wall_s, mem_bytes=mem_bytes)
        rec.update(solve_wall_s=s["wall_s"], solve_peak_rss=s["peak_rss_bytes"],
                   solve_exit=s["exit"], solve_killed=s["killed"])
        if (jd / "answer.json").exists():
            c_cmd = [py_bin, "-B", str(HERE / "check_wmaxcdcl.py"), str(q_path), str(jd), f"{wall_s:.1f}"]
            c = run_limited(c_cmd, core=core, wall_s=wall_s, mem_bytes=mem_bytes)
            try:
                cj = json.loads((c["stdout"] or "").strip().splitlines()[-1])
            except Exception:
                cj = {"accepted": False, "error": "no checker output", "stderr": c["stderr_tail"]}
            ans = json.loads((jd / "answer.json").read_text(encoding="utf-8"))
            rec.update(
                answer=ans.get("answer"),
                evidence=ans.get("evidence"),
                accepted=bool(cj.get("accepted")),
                claim=bool(cj.get("claim")),
                check_wall_s=c["wall_s"],
                check_peak_rss=c["peak_rss_bytes"],
                check_killed=c["killed"],
                check=cj,
                solver_meta={k: ans.get(k) for k in ("status", "best_objective", "encode_s", "notes")},
            )
        else:
            rec.update(answer=None, accepted=False, claim=False, check_wall_s=0.0)
    else:
        solver = "rs" if arm.startswith("roundingsat") else "cgss"
        if arm == "roundingsat-cg":
            cfg = "opt-cg"
        elif arm == "roundingsat-dec":
            cfg = "dec"
        else:
            cfg = "opt" if solver == "rs" else "wce"
        no_proof = arm.endswith("-nolog")
        s_cmd = [py_bin, "-B", str(V2_HARNESS / "baseline_arm.py"), str(q_path), str(jd),
                 "--solver", solver, "--config", cfg, "--wall", f"{wall_s:.1f}"]
        if no_proof:
            s_cmd.append("--no-proof")
        s = run_limited(s_cmd, core=core, wall_s=wall_s, mem_bytes=mem_bytes)
        rec.update(solve_wall_s=s["wall_s"], solve_peak_rss=s["peak_rss_bytes"],
                   solve_exit=s["exit"], solve_killed=s["killed"])
        if (jd / "answer.json").exists():
            c_cmd = [py_bin, "-B", str(V2_HARNESS / "check_baseline.py"), str(q_path), str(jd)]
            c = run_limited(c_cmd, core=core, wall_s=wall_s, mem_bytes=mem_bytes)
            try:
                cj = json.loads((c["stdout"] or "").strip().splitlines()[-1])
            except Exception:
                cj = {"accepted": False, "error": "no checker output", "stderr": c["stderr_tail"]}
            ans = json.loads((jd / "answer.json").read_text(encoding="utf-8"))
            rec.update(
                answer=ans.get("answer"),
                evidence=ans.get("evidence"),
                accepted=bool(cj.get("accepted")),
                claim=bool(cj.get("claim")),
                check_wall_s=c["wall_s"],
                check_peak_rss=c["peak_rss_bytes"],
                check_killed=c["killed"],
                check=cj,
                solver_meta={k: ans.get(k) for k in ("status", "best_objective", "encode_s", "notes")},
            )
        else:
            rec.update(answer=None, accepted=False, claim=False, check_wall_s=0.0)

    total_wall = round(float(rec["solve_wall_s"]) + float(rec.get("check_wall_s") or 0.0), 3)
    rec["total_wall_s"] = total_wall
    rec["e2e_accepted"] = bool(rec["accepted"] and total_wall <= wall_s)
    rec["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--arms", default="sixbit-v3-lean,roundingsat,cgss,roundingsat-nolog")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--cores", default="0,2")
    ap.add_argument("--wall", type=float, default=300.0)
    ap.add_argument("--mem-gib", type=int, default=40)
    ap.add_argument("--python-bin", default=sys.executable)
    args = ap.parse_args()

    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    cores = [int(c) for c in args.cores.split(",") if c.strip()]
    assert len(cores) >= args.workers, "Need at least --workers cores"
    mem_bytes = args.mem_gib * (1 << 30)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    rec_path = args.out_dir / "records.jsonl"
    done_tags: set[str] = set()
    if rec_path.exists():
        for line in rec_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done_tags.add(json.loads(line)["tag"])

    q_files = sorted(args.questions_dir.glob("*.json"))
    jobs = []
    for arm in arms:
        for qf in q_files:
            tag = f"{arm}.{qf.stem}"
            if tag not in done_tags:
                jobs.append({"tag": tag, "arm": arm, "question": str(qf)})

    print(f"Benchmark start: {len(jobs)} pending jobs ({len(done_tags)} already done), arms={arms}, workers={args.workers}, mem={args.mem_gib}GiB, wall={args.wall}s", flush=True)
    with open(args.out_dir / "run-log.jsonl", "a", encoding="utf-8") as lf:
        lf.write(json.dumps({"event": "start", "pending": len(jobs), "arms": arms, **host_state()}) + "\n")

    core_pool = list(cores[: args.workers])
    core_lock = threading.Lock()

    def worker(job: dict):
        with core_lock:
            c = core_pool.pop(0)
        try:
            rec = run_one_job(job, c, args.out_dir, args.wall, mem_bytes, args.python_bin)
        finally:
            with core_lock:
                core_pool.append(c)
        with WRITE_LOCK:
            with open(rec_path, "a", encoding="utf-8") as rf:
                rf.write(json.dumps(rec) + "\n")
            print(
                f"[DONE] {rec['tag']:42s} ans={str(rec['answer']):7s} acc={str(rec['accepted']):5s} "
                f"e2e={str(rec['e2e_accepted']):5s} solve={rec['solve_wall_s']:6.2f}s check={rec.get('check_wall_s', 0):5.2f}s "
                f"rss={(rec.get('solve_peak_rss') or 0)/1e9:.2f}GB",
                flush=True,
            )
        return rec

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(worker, jobs))

    with open(args.out_dir / "run-log.jsonl", "a", encoding="utf-8") as lf:
        lf.write(json.dumps({"event": "finish", **host_state()}) + "\n")
    print("ALL JOBS COMPLETED.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
