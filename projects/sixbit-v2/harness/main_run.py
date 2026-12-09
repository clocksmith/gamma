#!/usr/bin/env python3
"""The frozen v2 run (PROTOCOL.md §5, §7, §12): development tuning, then every scored question, then the score.

    python3 -B main_run.py QUESTIONS_DIR OUT_DIR [--workers 6] [--cores 0,1,2,3,4,5]

QUESTIONS_DIR holds DEV/, A08/, B1/, HOLDOUT/ and TB/ question files (build_questions.py).
Writes OUT_DIR/run-log.jsonl (start time, host load, GPU-timing lock state), OUT_DIR/tuning/,
OUT_DIR/tuning-choice.json, OUT_DIR/scored/records.jsonl and OUT_DIR/score.json.
Resumable: run_jobs.py skips tags already recorded.
"""
import argparse
import json
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIGS = {
    "sixbit": ["peel50", "peel25", "peel75", "hybrid50"],
    "roundingsat": ["dec", "dec-nolp", "opt", "opt-cg"],
    "cgss": ["wce-ss16-eq", "wce", "wce-noss", "wce-nostrat"],
}
NOLOG = {"roundingsat-nolog": "roundingsat", "cgss-nolog": "cgss"}
SOLVE_MEM = 16 * 2**30
CHECK_MEM = 16 * 2**30
LOCK = Path("/run/media/x/models/doe-gpu-timing.lock")


def host_state():
    load = open("/proc/loadavg").read().split()[:3]
    lock = {"path": str(LOCK), "exists": LOCK.exists()}
    if LOCK.exists():
        lock["held"] = subprocess.run(["flock", "-n", str(LOCK), "true"]).returncode != 0
    return {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "loadavg": load, "gpu_timing_lock": lock}


def log(out, event, **kw):
    with open(out / "run-log.jsonl", "a") as f:
        f.write(json.dumps({"event": event, **host_state(), **kw}) + "\n")


def run(spec_path, out_dir, workers, cores):
    subprocess.run([sys.executable, "-B", str(HERE / "run_jobs.py"), str(spec_path), str(out_dir),
                    "--workers", str(workers), "--cores", cores], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions")
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--cores", default="0,1,2,3,4,5")
    a = ap.parse_args()
    qd, out = Path(a.questions).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    log(out, "start")
    # 1. tuning on DEV, 120 s per question, every configuration of the logged arms
    dev = sorted(qd.glob("DEV/*.json"))
    jobs = [{"arm": arm, "config": c, "question": str(q), "tag": f"{arm}.{c}.{q.stem}"}
            for q in dev for arm, cs in CONFIGS.items() for c in cs]
    spec = out / "tuning-jobs.json"
    spec.write_text(json.dumps({"wall_s": 120, "check_wall_s": 1800, "solve_mem": SOLVE_MEM, "check_mem": CHECK_MEM,
                                "seed": 20261208, "jobs": jobs}))
    log(out, "tuning_start", jobs=len(jobs))
    run(spec, out / "tuning", a.workers, a.cores)
    stats = defaultdict(lambda: [0, 0.0])
    for l in open(out / "tuning/records.jsonl"):
        r = json.loads(l)
        s = stats[(r["arm"], r["config"])]
        s[0] += bool(r.get("cert_A"))
        s[1] += r.get("solve_wall_s") or 0.0
    choice = {}
    for arm, cs in CONFIGS.items():
        # most certified; then lower total wall; then the first listed configuration
        best = sorted(cs, key=lambda c: (-stats[(arm, c)][0], stats[(arm, c)][1], cs.index(c)))[0]
        choice[arm] = best
    for nl, twin in NOLOG.items():
        choice[nl] = choice[twin]
    (out / "tuning-choice.json").write_text(json.dumps(
        {"choice": choice, "stats": {f"{k[0]}|{k[1]}": v for k, v in sorted(stats.items())}}, indent=1))
    log(out, "tuning_done", choice=choice)
    # 2. scored questions, 300 s, all five arms interleaved in one shuffled queue
    scored = sorted(p for s in ("A08", "B1", "HOLDOUT", "TB") for p in qd.glob(f"{s}/*.json"))
    jobs = [{"arm": arm, "config": c, "question": str(q), "tag": f"{arm}.{q.parent.name}.{q.stem}"}
            for q in scored for arm, c in choice.items()]
    spec = out / "scored-jobs.json"
    spec.write_text(json.dumps({"wall_s": 300, "check_wall_s": 1800, "solve_mem": SOLVE_MEM, "check_mem": CHECK_MEM,
                                "seed": 20261208, "veripb_for_sixbit": True, "jobs": jobs}))
    log(out, "scored_start", jobs=len(jobs), questions=len(scored))
    run(spec, out / "scored", a.workers, a.cores)
    log(out, "scored_done")
    subprocess.run([sys.executable, "-B", str(HERE / "score.py"), str(out / "scored/records.jsonl"),
                    str(out / "score.json")], check=True)
    log(out, "end")


if __name__ == "__main__":
    main()
