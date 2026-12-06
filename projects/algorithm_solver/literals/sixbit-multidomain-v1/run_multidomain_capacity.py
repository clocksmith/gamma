#!/usr/bin/env python3
"""Matched single-core 4 GiB / 60 s multi-domain capacity, cascade,
RoundingSat+VeriPB, and exact 160-byte cap-toggle harness on `suby`.

Runs five arms per `(corpus_id, budget)` in fresh isolated `taskset -c 0`
subprocesses with kernel-enforced `4 GiB` `RLIMIT_AS`:
  1. `old_alone` (`W2_cap160`, 60.0 s)
  2. `peel_cascade` (`W2_cap160`, Peel(2.0 s) -> Old Six-Bit(60 - t_p1))
  3. `roundingsat_veripb` (`W2_cap160`, 60.0 s, OPB + RoundingSat + VeriPB 3.0.2)
  4. `peel_cap160` (`W2_cap160`, frozen peel_solver.py, 60.0 s — paired cap toggle)
  5. `peel_uncapped` (`W2_uncapped`, frozen peel_solver.py, 60.0 s — paired cap toggle)
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any

HERE = Path(__file__).resolve().parent
HYBRID_DIR = Path(
    os.environ.get(
        "GAMMA_HYBRID_DIR",
        str(Path.home() / "deco/gamma/projects/algorithm_solver/literals/capacity-hybrid-certificate-v1"),
    )
)
PYTHON_BIN = sys.executable

WALL_LIMIT_S = 60.0
PASS1_TIMEOUT_S = 2.0
REPLAY_LIMIT_S = 30.0
MEM_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
ROUNDINGSAT_BIN = os.environ.get("ROUNDINGSAT_BIN", "/tmp/sixbit-multidomain/bin/roundingsat")
VERIPB_BIN = os.environ.get("VERIPB_BIN", "/tmp/sixbit-multidomain/bin/veripb")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _set_limits(mem_bytes: int):
    def _preexec():
        if hasattr(os, "sched_setaffinity"):
            try:
                os.sched_setaffinity(0, {0})
            except OSError:
                pass
        resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
    return _preexec


PEEL_SOLVE_WORKER = """
import json, resource, sys, time
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["work_dir"])
from peel_solver import solve_peel

t0 = time.perf_counter()
budget = job["budget"]
j = budget - job["rank"]
res = solve_peel(
    job["programs"],
    rule=job["rule"],
    start_level=j,
    max_level=j,
    time_budget_s=max(0.2, job["solve_budget_s"]),
)
wall = round(time.perf_counter() - t0, 6)
rss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
cert = res.get("certificate")
if cert is not None and res.get("certified_lower_bound", 0) > budget:
    Path(job["cert_path"]).write_text(json.dumps(cert, separators=(",", ":")))
out = {
    "has_cert": cert is not None and res.get("certified_lower_bound", 0) > budget,
    "certified_lower_bound": res.get("certified_lower_bound"),
    "solve_wall_seconds": wall,
    "peak_rss_bytes": rss,
    "proof_bytes": res.get("certificate_bytes", 0),
    "nodes": res.get("certificate_nodes", 0),
    "leaf_kinds": res.get("leaf_kinds_used", []),
    "stopped_reason": res.get("stopped_reason"),
}
Path(sys.argv[2]).write_text(json.dumps(out))
"""

PEEL_REPLAY_WORKER = """
import json, sys
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["work_dir"])
from verify_peel import verify_peel_certificate, VerificationError

cert = json.loads(Path(job["cert_path"]).read_text())
try:
    vr = verify_peel_certificate(job["programs"], cert, expected_rule=job["rule"], enforce_caps=True)
    ok = bool(vr.get("valid") and vr.get("certified_lower_bound", 0) > job["budget"])
    out = {"replay_ok": ok, "replay_seconds": vr.get("verify_seconds"), "replay_note": f"lb={vr.get('certified_lower_bound')}"}
except VerificationError as exc:
    out = {"replay_ok": False, "replay_seconds": None, "replay_note": str(exc)}
Path(sys.argv[2]).write_text(json.dumps(out))
"""

OLD_SOLVE_WORKER = """
import json, resource, sys, time
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["hybrid_dir"])
from baseline_common import preprocess_corpus, run_lagrangian_dual
from hybrid import solve_hybrid_certificate

t0 = time.perf_counter()
budget = job["budget"]
j = budget - job["rank"]
limit_s = max(0.5, job["solve_budget_s"])
programs = job["programs"]
try:
    pre = preprocess_corpus(programs)
    global_lb = 0
    global_pots = None
    lag_cap = min(4.0, max(0.5, limit_s * 0.15))
    lag = run_lagrangian_dual(pre, allowed_tids=None, target_refute_t=budget, time_budget_s=lag_cap, max_iters=200, extract_primal=False)
    if lag.get("certified_lower_bound", 0) > global_lb and lag.get("potentials"):
        global_lb = lag["certified_lower_bound"]
        global_pots = lag["potentials"]
    rem = max(0.2, limit_s - (time.perf_counter() - t0))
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
    wall = round(time.perf_counter() - t0, 6)
    rss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    cert = hres.get("certificate")
    dict_cand = hres.get("dictionary")
    has_cert = cert is not None and hres.get("certified_lower_bound", 0) > budget
    has_dict = (not has_cert) and (dict_cand is not None and len(dict_cand) <= budget)
    if has_cert:
        Path(job["cert_path"]).write_text(json.dumps(cert, separators=(",", ":")))
    elif has_dict:
        Path(job["dict_path"]).write_text(json.dumps(dict_cand))
    out = {
        "has_cert": has_cert,
        "has_dict": has_dict,
        "certified_lower_bound": hres.get("certified_lower_bound"),
        "solve_wall_seconds": wall,
        "peak_rss_bytes": rss,
        "proof_bytes": hres.get("certificate_bytes", 0),
        "nodes": hres.get("certificate_nodes", 0),
        "leaf_kinds": hres.get("leaf_kinds_used", []),
        "stopped_reason": hres.get("stopped_reason"),
    }
except MemoryError as exc:
    out = {
        "has_cert": False,
        "has_dict": False,
        "oom": True,
        "solve_wall_seconds": round(time.perf_counter() - t0, 6),
        "peak_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024),
        "stopped_reason": f"MemoryError: {exc}",
    }
Path(sys.argv[2]).write_text(json.dumps(out))
"""

OLD_REPLAY_WORKER = """
import json, sys, time
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
sys.path.insert(0, job["hybrid_dir"])
from verify_independent import verify_certificate, verify_dictionary_w2

mode = job["mode"]
t0 = time.perf_counter()
try:
    if mode == "cert":
        cert = json.loads(Path(job["cert_path"]).read_text())
        vr = verify_certificate(job["programs"], cert, enforce_caps=True)
        ok = bool(vr.get("valid") and vr.get("certified_lower_bound", 0) > job["budget"])
        out = {"replay_ok": ok, "replay_seconds": vr.get("verify_seconds"), "replay_note": f"lb={vr.get('certified_lower_bound')}"}
    else:
        d = json.loads(Path(job["dict_path"]).read_text())
        sz = verify_dictionary_w2(job["programs"], d)
        ok = sz <= job["budget"]
        out = {"replay_ok": ok, "replay_seconds": round(time.perf_counter() - t0, 6), "replay_note": f"dict_len={sz}"}
except Exception as exc:
    out = {"replay_ok": False, "replay_seconds": round(time.perf_counter() - t0, 6), "replay_note": str(exc)}
Path(sys.argv[2]).write_text(json.dumps(out))
"""

PB_WORKER = """
import json, os, sys, tempfile
from pathlib import Path
job = json.loads(Path(sys.argv[1]).read_text())
os.environ["ROUNDINGSAT_BIN"] = job["roundingsat_bin"]
os.environ["VERIPB_BIN"] = job["veripb_bin"]
sys.path.insert(0, job["work_dir"])
from pb_w2_peel_race import solve_and_verify_pb
with tempfile.TemporaryDirectory(prefix="pb-work-") as td:
    res = solve_and_verify_pb(
        job["programs"],
        job["budget"],
        Path(td),
        "pbjob",
        cap_bytes=job["cap_bytes"],
        wall_limit_s=job["wall_limit_s"],
        mem_bytes=job["mem_bytes"],
        replay_limit_s=job["replay_limit_s"],
    )
Path(sys.argv[2]).write_text(json.dumps(res))
"""


def _spawn(code: str, payload: dict[str, Any], mem_bytes: int, timeout_s: float) -> tuple[bool, float, dict[str, Any]]:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as jf:
        json.dump(payload, jf)
        job_path = jf.name
    out_path = job_path + ".out.json"
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            ["taskset", "-c", "0", PYTHON_BIN, "-c", code, job_path, out_path],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            preexec_fn=_set_limits(mem_bytes),
            check=False,
        )
        wall = round(time.perf_counter() - t0, 6)
        if Path(out_path).exists():
            return False, wall, json.loads(Path(out_path).read_text(encoding="utf-8"))
        return False, wall, {
            "crash": True,
            "returncode": proc.returncode,
            "stderr_tail": (proc.stdout + "\n" + proc.stderr).strip()[-300:],
        }
    except subprocess.TimeoutExpired:
        wall = round(time.perf_counter() - t0, 6)
        return True, wall, {}
    finally:
        for p in (job_path, out_path):
            if os.path.exists(p):
                os.unlink(p)


def run_peel_job(programs: list[str], rule: str, rank: int, budget: int, solve_budget_s: float, hard_timeout_s: float) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="peel-md-") as tmp:
        cert_path = str(Path(tmp) / "cert.json")
        timed_out, outer_wall, sres = _spawn(
            PEEL_SOLVE_WORKER,
            {
                "work_dir": str(HERE),
                "programs": programs,
                "rule": rule,
                "rank": rank,
                "budget": budget,
                "solve_budget_s": solve_budget_s,
                "cert_path": cert_path,
            },
            mem_bytes=MEM_LIMIT_BYTES,
            timeout_s=hard_timeout_s,
        )
        if timed_out:
            return {"status": "TIMEOUT", "solve_wall_seconds": round(outer_wall, 6), "peak_rss_bytes": 0, "proof_bytes": 0, "nodes": 0, "leaf_kinds": [], "replay_ok": None, "replay_seconds": None, "replay_note": f"hard timeout {hard_timeout_s}s"}
        if sres.get("crash"):
            return {"status": "CRASH", "solve_wall_seconds": round(outer_wall, 6), "peak_rss_bytes": 0, "proof_bytes": 0, "nodes": 0, "leaf_kinds": [], "replay_ok": None, "replay_seconds": None, "replay_note": sres.get("stderr_tail")}
        solve_wall = sres["solve_wall_seconds"]
        if not sres.get("has_cert") or not Path(cert_path).exists():
            return {"status": "NO_CERT", "solve_wall_seconds": solve_wall, "peak_rss_bytes": sres.get("peak_rss_bytes", 0), "proof_bytes": sres.get("proof_bytes", 0), "nodes": sres.get("nodes", 0), "leaf_kinds": sres.get("leaf_kinds", []), "replay_ok": None, "replay_seconds": None, "replay_note": sres.get("stopped_reason")}
        r_to, _, rres = _spawn(
            PEEL_REPLAY_WORKER,
            {"work_dir": str(HERE), "programs": programs, "rule": rule, "budget": budget, "cert_path": cert_path},
            mem_bytes=MEM_LIMIT_BYTES,
            timeout_s=REPLAY_LIMIT_S,
        )
        if r_to:
            rres = {"replay_ok": False, "replay_seconds": REPLAY_LIMIT_S, "replay_note": "replay timeout"}
        return {
            "status": "UNSAT",
            "solve_wall_seconds": solve_wall,
            "peak_rss_bytes": sres.get("peak_rss_bytes", 0),
            "proof_bytes": sres.get("proof_bytes", 0),
            "nodes": sres.get("nodes", 0),
            "leaf_kinds": sres.get("leaf_kinds", []),
            "replay_ok": rres.get("replay_ok"),
            "replay_seconds": rres.get("replay_seconds"),
            "replay_note": rres.get("replay_note"),
        }


def run_old_job(programs: list[str], rank: int, budget: int, solve_budget_s: float, hard_timeout_s: float) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="old-md-") as tmp:
        cert_path = str(Path(tmp) / "cert.json")
        dict_path = str(Path(tmp) / "dict.json")
        timed_out, outer_wall, sres = _spawn(
            OLD_SOLVE_WORKER,
            {
                "hybrid_dir": str(HYBRID_DIR),
                "programs": programs,
                "rank": rank,
                "budget": budget,
                "solve_budget_s": solve_budget_s,
                "cert_path": cert_path,
                "dict_path": dict_path,
            },
            mem_bytes=MEM_LIMIT_BYTES,
            timeout_s=hard_timeout_s,
        )
        if timed_out:
            return {"status": "TIMEOUT", "solve_wall_seconds": round(outer_wall, 6), "peak_rss_bytes": 0, "proof_bytes": 0, "nodes": 0, "leaf_kinds": [], "replay_ok": None, "replay_seconds": None, "replay_note": f"hard timeout {hard_timeout_s}s"}
        if sres.get("crash"):
            return {"status": "CRASH", "solve_wall_seconds": round(outer_wall, 6), "peak_rss_bytes": 0, "proof_bytes": 0, "nodes": 0, "leaf_kinds": [], "replay_ok": None, "replay_seconds": None, "replay_note": sres.get("stderr_tail")}
        solve_wall = sres["solve_wall_seconds"]
        if sres.get("oom"):
            return {"status": "OOM", "solve_wall_seconds": solve_wall, "peak_rss_bytes": sres.get("peak_rss_bytes", 0), "proof_bytes": 0, "nodes": 0, "leaf_kinds": [], "replay_ok": None, "replay_seconds": None, "replay_note": sres.get("stopped_reason")}
        if sres.get("has_cert") and Path(cert_path).exists():
            status, mode = "UNSAT", "cert"
        elif sres.get("has_dict") and Path(dict_path).exists():
            status, mode = "SAT", "dict"
        else:
            return {"status": "NO_CERT", "solve_wall_seconds": solve_wall, "peak_rss_bytes": sres.get("peak_rss_bytes", 0), "proof_bytes": sres.get("proof_bytes", 0), "nodes": sres.get("nodes", 0), "leaf_kinds": sres.get("leaf_kinds", []), "replay_ok": None, "replay_seconds": None, "replay_note": sres.get("stopped_reason")}
        r_to, _, rres = _spawn(
            OLD_REPLAY_WORKER,
            {"hybrid_dir": str(HYBRID_DIR), "programs": programs, "budget": budget, "mode": mode, "cert_path": cert_path, "dict_path": dict_path},
            mem_bytes=MEM_LIMIT_BYTES,
            timeout_s=REPLAY_LIMIT_S,
        )
        if r_to:
            rres = {"replay_ok": False, "replay_seconds": REPLAY_LIMIT_S, "replay_note": "replay timeout"}
        return {
            "status": status,
            "solve_wall_seconds": solve_wall,
            "peak_rss_bytes": sres.get("peak_rss_bytes", 0),
            "proof_bytes": sres.get("proof_bytes", 0),
            "nodes": sres.get("nodes", 0),
            "leaf_kinds": sres.get("leaf_kinds", []),
            "replay_ok": rres.get("replay_ok"),
            "replay_seconds": rres.get("replay_seconds"),
            "replay_note": rres.get("replay_note"),
        }


def run_pb_job(programs: list[str], budget: int) -> dict[str, Any]:
    timed_out, outer_wall, sres = _spawn(
        PB_WORKER,
        {
            "work_dir": str(HERE),
            "programs": programs,
            "budget": budget,
            "cap_bytes": 160,
            "wall_limit_s": WALL_LIMIT_S,
            "mem_bytes": MEM_LIMIT_BYTES,
            "replay_limit_s": REPLAY_LIMIT_S,
            "roundingsat_bin": ROUNDINGSAT_BIN,
            "veripb_bin": VERIPB_BIN,
        },
        mem_bytes=MEM_LIMIT_BYTES + 256 * 1024 * 1024,
        timeout_s=WALL_LIMIT_S + REPLAY_LIMIT_S + 5.0,
    )
    if timed_out:
        return {"status": "TIMEOUT", "total_wall_seconds": round(outer_wall, 6), "replay_ok": None}
    return sres


def run_cascade_job(programs: list[str], rank: int, budget: int) -> dict[str, Any]:
    p1 = run_peel_job(programs, "W2_cap160", rank, budget, PASS1_TIMEOUT_S, PASS1_TIMEOUT_S)
    if p1["status"] == "UNSAT" and p1["replay_ok"]:
        return {
            "cascade_path": "peel_hit",
            "status": "UNSAT",
            "replay_ok": True,
            "replay_seconds": p1["replay_seconds"],
            "replay_note": p1["replay_note"],
            "total_solve_wall_seconds": p1["solve_wall_seconds"],
            "pass1_peel": p1,
            "pass2_old": None,
            "peak_rss_bytes": p1["peak_rss_bytes"],
            "proof_bytes": p1["proof_bytes"],
            "nodes": p1["nodes"],
        }
    rem = max(0.5, WALL_LIMIT_S - p1["solve_wall_seconds"])
    p2 = run_old_job(programs, rank, budget, rem, rem + 1.0)
    reason = "fallback_after_timeout" if p1["status"] == "TIMEOUT" else f"fallback_after_{p1['status'].lower()}"
    return {
        "cascade_path": reason,
        "status": p2["status"],
        "replay_ok": p2["replay_ok"],
        "replay_seconds": p2["replay_seconds"],
        "replay_note": p2["replay_note"],
        "total_solve_wall_seconds": round(p1["solve_wall_seconds"] + p2["solve_wall_seconds"], 6),
        "pass1_peel": p1,
        "pass2_old": p2,
        "peak_rss_bytes": max(p1.get("peak_rss_bytes", 0), p2.get("peak_rss_bytes", 0)),
        "proof_bytes": p2.get("proof_bytes", 0),
        "nodes": p2.get("nodes", 0),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instances", default=str(HERE / "instances-multidomain.json"))
    ap.add_argument("--out-dir", default=str(HERE))
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "multidomain-capacity-log.jsonl"
    if log_path.exists():
        log_path.unlink()

    suite = json.loads(Path(args.instances).read_text(encoding="utf-8"))
    pinned = {
        "peel_solver.py": sha256_file(HERE / "peel_solver.py"),
        "verify_peel.py": sha256_file(HERE / "verify_peel.py"),
        "pb_w2_peel_race.py": sha256_file(HERE / "pb_w2_peel_race.py"),
        "hybrid.py": sha256_file(HYBRID_DIR / "hybrid.py"),
        "verify_independent.py": sha256_file(HYBRID_DIR / "verify_independent.py"),
        "roundingsat": sha256_file(Path(ROUNDINGSAT_BIN)),
        "veripb": sha256_file(Path(VERIPB_BIN)),
    }

    cap_questions: dict[str, Any] = {}
    toggle_questions: dict[str, Any] = {}
    items = [(cid, c, b) for cid, c in sorted(suite["corpora"].items()) for b in c["budgets"]]
    print(f"=== Running {len(items)} multi-domain capacity & cap-toggle questions ===", flush=True)

    for idx, (cid, corpus, budget) in enumerate(items, 1):
        key = f"{cid}:{budget}"
        programs = corpus["programs"]
        rank = corpus["block_rank"]
        domain = corpus["domain"]
        old = run_old_job(programs, rank, budget, WALL_LIMIT_S, WALL_LIMIT_S + 1.0)
        casc = run_cascade_job(programs, rank, budget)
        pb = run_pb_job(programs, budget)
        cap160 = run_peel_job(programs, "W2_cap160", rank, budget, WALL_LIMIT_S, WALL_LIMIT_S)
        uncap = run_peel_job(programs, "W2_uncapped", rank, budget, WALL_LIMIT_S, WALL_LIMIT_S)

        cap_row = {
            "corpus_id": cid,
            "domain": domain,
            "format": corpus["format"],
            "file_names": corpus["file_names"],
            "alphabet": corpus["alphabet"],
            "rank": rank,
            "nullity": corpus["nullity"],
            "budget": budget,
            "old_alone": old,
            "peel_cascade": casc,
            "roundingsat_veripb": pb,
        }
        tog_row = {
            "corpus_id": cid,
            "domain": domain,
            "format": corpus["format"],
            "rank": rank,
            "nullity": corpus["nullity"],
            "budget": budget,
            "W2_cap160": cap160,
            "W2_uncapped": uncap,
        }
        cap_questions[key] = cap_row
        toggle_questions[key] = tog_row
        with log_path.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps({"key": key, "capacity": cap_row, "cap_toggle": tog_row}) + "\n")
        print(
            f"[{idx:02d}/{len(items)}] {key:7s} ({domain:17s} d={corpus['nullity']}) | "
            f"old={old['status']:7s}({old['solve_wall_seconds']:5.2f}s) | "
            f"casc={casc['status']:7s}[{casc['cascade_path'][:12]:12s}]({casc['total_solve_wall_seconds']:5.2f}s) | "
            f"pb={pb.get('status','?'):7s}({pb.get('total_wall_seconds',0):5.2f}s) | "
            f"cap={cap160['status']:7s} vs unc={uncap['status']:7s}",
            flush=True,
        )

    # Contradiction check across all W2_cap160 arms per corpus
    by_corpus: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    for key, row in cap_questions.items():
        cid, b = row["corpus_id"], row["budget"]
        for arm_name in ("old_alone", "peel_cascade", "roundingsat_veripb"):
            r = row[arm_name]
            if r.get("status") in ("SAT", "UNSAT") and r.get("replay_ok"):
                by_corpus[cid].append((b, arm_name, r["status"]))
        c160 = toggle_questions[key]["W2_cap160"]
        if c160.get("status") in ("SAT", "UNSAT") and c160.get("replay_ok"):
            by_corpus[cid].append((b, "peel_cap160", c160["status"]))

    contradictions = []
    for cid, entries in sorted(by_corpus.items()):
        sat_b = [b for b, _, s in entries if s == "SAT"]
        unsat_b = [b for b, _, s in entries if s == "UNSAT"]
        if sat_b and unsat_b and min(sat_b) <= max(unsat_b):
            contradictions.append({"corpus_id": cid, "min_sat": min(sat_b), "max_unsat": max(unsat_b)})

    by_domain: dict[str, dict[str, Any]] = {}
    for key, row in cap_questions.items():
        d = row["domain"]
        rec = by_domain.setdefault(d, {"questions": 0, "old_no": 0, "old_yes": 0, "casc_no": 0, "casc_yes": 0, "pb_no": 0, "pb_yes": 0, "peel_hit": 0, "cap160_no": 0, "uncapped_no": 0, "old_wall_s": 0.0, "casc_wall_s": 0.0})
        rec["questions"] += 1
        if row["old_alone"]["status"] == "UNSAT" and row["old_alone"]["replay_ok"]:
            rec["old_no"] += 1
        if row["old_alone"]["status"] == "SAT" and row["old_alone"]["replay_ok"]:
            rec["old_yes"] += 1
        if row["peel_cascade"]["status"] == "UNSAT" and row["peel_cascade"]["replay_ok"]:
            rec["casc_no"] += 1
        if row["peel_cascade"]["status"] == "SAT" and row["peel_cascade"]["replay_ok"]:
            rec["casc_yes"] += 1
        if row["peel_cascade"]["cascade_path"] == "peel_hit":
            rec["peel_hit"] += 1
        if row["roundingsat_veripb"].get("status") == "UNSAT" and row["roundingsat_veripb"].get("replay_ok"):
            rec["pb_no"] += 1
        if row["roundingsat_veripb"].get("status") == "SAT" and row["roundingsat_veripb"].get("replay_ok"):
            rec["pb_yes"] += 1
        rec["old_wall_s"] = round(rec["old_wall_s"] + row["old_alone"]["solve_wall_seconds"], 3)
        rec["casc_wall_s"] = round(rec["casc_wall_s"] + row["peel_cascade"]["total_solve_wall_seconds"], 3)
        tr = toggle_questions[key]
        if tr["W2_cap160"]["status"] == "UNSAT" and tr["W2_cap160"]["replay_ok"]:
            rec["cap160_no"] += 1
        if tr["W2_uncapped"]["status"] == "UNSAT" and tr["W2_uncapped"]["replay_ok"]:
            rec["uncapped_no"] += 1

    old_wall_sum = round(sum(r["old_alone"]["solve_wall_seconds"] for r in cap_questions.values()), 3)
    casc_wall_sum = round(sum(r["peel_cascade"]["total_solve_wall_seconds"] for r in cap_questions.values()), 3)
    both_no_ratios = [
        r["old_alone"]["solve_wall_seconds"] / r["peel_cascade"]["total_solve_wall_seconds"]
        for r in cap_questions.values()
        if r["old_alone"]["status"] == "UNSAT" and r["peel_cascade"]["status"] == "UNSAT" and r["peel_cascade"]["total_solve_wall_seconds"] > 0
    ]

    cap_summary = {
        "questions": len(cap_questions),
        "contradictions": contradictions,
        "old_verified_no": sum(1 for r in cap_questions.values() if r["old_alone"]["status"] == "UNSAT" and r["old_alone"]["replay_ok"]),
        "old_verified_yes": sum(1 for r in cap_questions.values() if r["old_alone"]["status"] == "SAT" and r["old_alone"]["replay_ok"]),
        "cascade_verified_no": sum(1 for r in cap_questions.values() if r["peel_cascade"]["status"] == "UNSAT" and r["peel_cascade"]["replay_ok"]),
        "cascade_verified_yes": sum(1 for r in cap_questions.values() if r["peel_cascade"]["status"] == "SAT" and r["peel_cascade"]["replay_ok"]),
        "pb_verified_no": sum(1 for r in cap_questions.values() if r["roundingsat_veripb"].get("status") == "UNSAT" and r["roundingsat_veripb"].get("replay_ok")),
        "pb_verified_yes": sum(1 for r in cap_questions.values() if r["roundingsat_veripb"].get("status") == "SAT" and r["roundingsat_veripb"].get("replay_ok")),
        "old_total_solve_wall_s": old_wall_sum,
        "cascade_total_solve_wall_s": casc_wall_sum,
        "median_paired_no_speedup": round(statistics.median(both_no_ratios), 4) if both_no_ratios else None,
        "by_domain": by_domain,
    }

    cap160_keys = [k for k, r in toggle_questions.items() if r["W2_cap160"]["status"] == "UNSAT" and r["W2_cap160"]["replay_ok"]]
    uncap_keys = [k for k, r in toggle_questions.items() if r["W2_uncapped"]["status"] == "UNSAT" and r["W2_uncapped"]["replay_ok"]]
    tog_summary = {
        "questions": len(toggle_questions),
        "cap160_verified_no": len(cap160_keys),
        "uncapped_verified_no": len(uncap_keys),
        "cap160_only_keys": sorted(set(cap160_keys) - set(uncap_keys)),
        "both_keys": sorted(set(cap160_keys) & set(uncap_keys)),
        "uncapped_only_keys": sorted(set(uncap_keys) - set(cap160_keys)),
        "by_domain": {d: {"questions": v["questions"], "cap160_no": v["cap160_no"], "uncapped_no": v["uncapped_no"]} for d, v in by_domain.items()},
    }

    host = {"node": platform.node(), "machine": platform.machine(), "release": platform.release(), "python": platform.python_version()}
    limits = {"solve_wall_s": WALL_LIMIT_S, "pass1_timeout_s": PASS1_TIMEOUT_S, "replay_s": REPLAY_LIMIT_S, "mem_bytes": MEM_LIMIT_BYTES, "cores": 1}

    (out_dir / "multidomain-capacity-receipt.json").write_text(json.dumps({"schema": "sixbit-multidomain-capacity/v1", "host": host, "pinned_sha256": pinned, "limits": limits, "summary": cap_summary, "questions": cap_questions}, indent=2) + "\n")
    (out_dir / "multidomain-cap-toggle-receipt.json").write_text(json.dumps({"schema": "sixbit-multidomain-cap-toggle/v1", "host": host, "pinned_sha256": pinned, "limits": limits, "summary": tog_summary, "questions": toggle_questions}, indent=2) + "\n")

    print("\n=== MULTIDOMAIN CAPACITY SUMMARY ===", flush=True)
    print(json.dumps(cap_summary, indent=2), flush=True)
    print("\n=== MULTIDOMAIN CAP TOGGLE SUMMARY ===", flush=True)
    print(json.dumps(tog_summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
