#!/usr/bin/env python3
"""Run (arm, config, question) jobs under the shared limits, then check each answer.

    python3 -B run_jobs.py JOBS.json OUT_DIR [--workers 8] [--cores 0,1,...]

JOBS.json: {"wall_s": 300, "check_wall_s": 1800, "solve_mem": bytes, "check_mem": bytes,
            "seed": 20261208, "jobs": [{"arm", "config", "question", "tag"}]}
Writes OUT_DIR/<tag>/... per job and appends one record per job to OUT_DIR/records.jsonl.
Arms are defined in arms.py.
"""
import argparse
import json
import queue
import random
import threading
import time
from pathlib import Path

import arms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs")
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--cores", default="0,1,2,3,4,5,6,7")
    a = ap.parse_args()
    spec = json.loads(Path(a.jobs).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    done = set()
    rec_path = out / "records.jsonl"
    if rec_path.exists():
        done = {json.loads(l)["tag"] for l in rec_path.read_text().splitlines() if l.strip()}
    jobs = [j for j in spec["jobs"] if j["tag"] not in done]
    random.Random(spec.get("seed", 20261208)).shuffle(jobs)
    cores = [int(c) for c in a.cores.split(",")]
    q = queue.Queue()
    for j in jobs:
        q.put(j)
    lock = threading.Lock()

    def worker(core):
        while True:
            try:
                j = q.get_nowait()
            except queue.Empty:
                return
            jd = out / j["tag"]
            jd.mkdir(parents=True, exist_ok=True)
            t0 = time.time()
            load0 = open("/proc/loadavg").read().split()[:3] if Path("/proc/loadavg").exists() else None
            try:
                rec = arms.run_and_check(j, jd, core=core, wall_s=spec["wall_s"], solve_mem=spec["solve_mem"],
                                         check_wall_s=spec["check_wall_s"], check_mem=spec["check_mem"],
                                         veripb_for_sixbit=spec.get("veripb_for_sixbit", False))
            except Exception as exc:
                rec = {"error": repr(exc)[:400]}
            load1 = open("/proc/loadavg").read().split()[:3] if Path("/proc/loadavg").exists() else None
            rec.update(tag=j["tag"], arm=j["arm"], config=j["config"], core=core, started=t0,
                       host_load_start=load0, host_load_end=load1)
            with lock:
                with open(rec_path, "a") as f:
                    f.write(json.dumps(rec) + "\n")
                print(j["tag"], rec.get("answer"), rec.get("cert_A"), rec.get("solve_wall_s"), flush=True)

    ts = [threading.Thread(target=worker, args=(cores[i % len(cores)],)) for i in range(min(a.workers, len(cores)))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    main()
