#!/usr/bin/env python3
"""Focused matched follow-up harness on `suby`:
  Experiment A (Cap Toggle): frozen `peel_solver.py` + `verify_peel.py` under BOTH
    `W2_cap160` and `W2_uncapped` across all 59 questions (`D01..D16` + `U01..U08`).
  Experiment B (Cascade vs Baseline): frozen `Peel(2.0 s) -> Old Six-Bit(60 - t_p1)`
    vs `Old Six-Bit(60.0 s)` alone across all 43 Stratum A (`W2_cap160`) questions,
    explicitly tracking `D07:54` and `D07:55` as regressions.

Zero edits to any frozen solver (`peel_solver.py`, `verify_peel.py`, `hybrid.py`,
`verify_independent.py`). Every solve and replay runs in a fresh `taskset -c 0`
subprocess with `4 GiB` `RLIMIT_AS`.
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
import tempfile
import time
from pathlib import Path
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


def run_peel_job(
    programs: list[str],
    rule: str,
    rank: int,
    budget: int,
    solve_budget_s: float,
    hard_timeout_s: float,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="peel-job-") as tmp:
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
            return {
                "status": "TIMEOUT",
                "solve_wall_seconds": round(outer_wall, 6),
                "peak_rss_bytes": 0,
                "proof_bytes": 0,
                "nodes": 0,
                "leaf_kinds": [],
                "replay_ok": None,
                "replay_seconds": None,
                "replay_note": f"hard timeout {hard_timeout_s}s",
            }
        if sres.get("crash"):
            return {
                "status": "CRASH",
                "solve_wall_seconds": round(outer_wall, 6),
                "peak_rss_bytes": 0,
                "proof_bytes": 0,
                "nodes": 0,
                "leaf_kinds": [],
                "replay_ok": None,
                "replay_seconds": None,
                "replay_note": sres.get("stderr_tail"),
            }
        solve_wall = sres["solve_wall_seconds"]
        if not sres.get("has_cert") or not Path(cert_path).exists():
            return {
                "status": "NO_CERT",
                "solve_wall_seconds": solve_wall,
                "peak_rss_bytes": sres.get("peak_rss_bytes", 0),
                "proof_bytes": sres.get("proof_bytes", 0),
                "nodes": sres.get("nodes", 0),
                "leaf_kinds": sres.get("leaf_kinds", []),
                "replay_ok": None,
                "replay_seconds": None,
                "replay_note": sres.get("stopped_reason"),
            }
        r_to, _, rres = _spawn(
            PEEL_REPLAY_WORKER,
            {
                "work_dir": str(HERE),
                "programs": programs,
                "rule": rule,
                "budget": budget,
                "cert_path": cert_path,
            },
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


def run_old_job(
    programs: list[str],
    rank: int,
    budget: int,
    solve_budget_s: float,
    hard_timeout_s: float,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="old-job-") as tmp:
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
            return {
                "status": "TIMEOUT",
                "solve_wall_seconds": round(outer_wall, 6),
                "peak_rss_bytes": 0,
                "proof_bytes": 0,
                "nodes": 0,
                "leaf_kinds": [],
                "replay_ok": None,
                "replay_seconds": None,
                "replay_note": f"hard timeout {hard_timeout_s}s",
            }
        if sres.get("crash"):
            return {
                "status": "CRASH",
                "solve_wall_seconds": round(outer_wall, 6),
                "peak_rss_bytes": 0,
                "proof_bytes": 0,
                "nodes": 0,
                "leaf_kinds": [],
                "replay_ok": None,
                "replay_seconds": None,
                "replay_note": sres.get("stderr_tail"),
            }
        if sres.get("oom"):
            return {
                "status": "OOM",
                "solve_wall_seconds": sres["solve_wall_seconds"],
                "peak_rss_bytes": sres.get("peak_rss_bytes", 0),
                "proof_bytes": 0,
                "nodes": 0,
                "leaf_kinds": [],
                "replay_ok": None,
                "replay_seconds": None,
                "replay_note": sres.get("stopped_reason"),
            }
        solve_wall = sres["solve_wall_seconds"]
        if sres.get("has_cert") and Path(cert_path).exists():
            r_to, _, rres = _spawn(
                OLD_REPLAY_WORKER,
                {"hybrid_dir": str(HYBRID_DIR), "programs": programs, "budget": budget, "mode": "cert", "cert_path": cert_path},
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
        if sres.get("has_dict") and Path(dict_path).exists():
            r_to, _, rres = _spawn(
                OLD_REPLAY_WORKER,
                {"hybrid_dir": str(HYBRID_DIR), "programs": programs, "budget": budget, "mode": "dict", "dict_path": dict_path},
                mem_bytes=MEM_LIMIT_BYTES,
                timeout_s=REPLAY_LIMIT_S,
            )
            return {
                "status": "SAT",
                "solve_wall_seconds": solve_wall,
                "peak_rss_bytes": sres.get("peak_rss_bytes", 0),
                "proof_bytes": 0,
                "nodes": 0,
                "leaf_kinds": [],
                "replay_ok": rres.get("replay_ok"),
                "replay_seconds": rres.get("replay_seconds"),
                "replay_note": rres.get("replay_note"),
            }
        return {
            "status": "NO_CERT",
            "solve_wall_seconds": solve_wall,
            "peak_rss_bytes": sres.get("peak_rss_bytes", 0),
            "proof_bytes": 0,
            "nodes": 0,
            "leaf_kinds": [],
            "replay_ok": None,
            "replay_seconds": None,
            "replay_note": sres.get("stopped_reason"),
        }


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

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "cascade-cap-toggle.jsonl"
    if log_path.exists():
        log_path.unlink()

    pinned_hashes = {
        "peel_solver.py": sha256_file(HERE / "peel_solver.py"),
        "verify_peel.py": sha256_file(HERE / "verify_peel.py"),
        "hybrid.py": sha256_file(HYBRID_DIR / "hybrid.py"),
        "verify_independent.py": sha256_file(HYBRID_DIR / "verify_independent.py"),
    }

    corpora = json.loads(args.instances.read_text(encoding="utf-8"))["corpora"]
    all_questions: list[dict[str, Any]] = []
    for cid in sorted(corpora):
        c = corpora[cid]
        for b in c["budgets"]:
            all_questions.append({
                "corpus_id": cid,
                "stratum": c["stratum"],
                "source": c["source"],
                "language": c["language"],
                "rank": c["rank"],
                "alphabet": c["alphabet"],
                "nullity": c["nullity"],
                "budget": b,
                "programs": c["programs"],
            })

    def log_row(obj: dict[str, Any]) -> None:
        with log_path.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps(obj) + "\n")

    # =========================================================================
    # Experiment A: Exact 160-byte Cap Toggle across ALL 59 questions (24 corpora)
    # =========================================================================
    print(f"=== EXPERIMENT A: 160-byte cap toggle across {len(all_questions)} questions ===", flush=True)
    cap_rows: dict[str, dict[str, Any]] = {}
    for qi, q in enumerate(all_questions, 1):
        qkey = f"{q['corpus_id']}:{q['budget']}"
        r_cap = run_peel_job(q["programs"], "W2_cap160", q["rank"], q["budget"], solve_budget_s=WALL_LIMIT_S - 0.5, hard_timeout_s=WALL_LIMIT_S)
        r_unc = run_peel_job(q["programs"], "W2_uncapped", q["rank"], q["budget"], solve_budget_s=WALL_LIMIT_S - 0.5, hard_timeout_s=WALL_LIMIT_S)
        entry = {
            "experiment": "cap_toggle",
            "corpus_id": q["corpus_id"],
            "stratum": q["stratum"],
            "source": q["source"],
            "language": q["language"],
            "rank": q["rank"],
            "nullity": q["nullity"],
            "budget": q["budget"],
            "W2_cap160": r_cap,
            "W2_uncapped": r_unc,
        }
        cap_rows[qkey] = entry
        log_row(entry)
        print(
            f"[A {qi:02d}/{len(all_questions)}] {qkey:8s} ({q['stratum'][:1]} {q['source']:8s} d={q['nullity']:2d}) | "
            f"cap160={r_cap['status']:7s} ({r_cap['solve_wall_seconds']:.2f}s) | "
            f"uncapped={r_unc['status']:7s} ({r_unc['solve_wall_seconds']:.2f}s)",
            flush=True,
        )

    def _is_vno(r: dict[str, Any]) -> bool:
        return r.get("status") == "UNSAT" and r.get("replay_ok") is True

    # Soundness check: uncapped verified NO implies cap160 cannot be SAT (none SAT here, still check uncapped->cap monotonicity across verified NO)
    cap_summary: dict[str, Any] = {}
    for label, filt in (
        ("all_59", lambda r: True),
        ("stratum_A_43", lambda r: r["stratum"] == "A_cap160"),
        ("stratum_B_16", lambda r: r["stratum"] == "B_uncapped"),
    ):
        sub = [r for r in cap_rows.values() if filt(r)]
        c_only = [f"{r['corpus_id']}:{r['budget']}" for r in sub if _is_vno(r["W2_cap160"]) and not _is_vno(r["W2_uncapped"])]
        both = [f"{r['corpus_id']}:{r['budget']}" for r in sub if _is_vno(r["W2_cap160"]) and _is_vno(r["W2_uncapped"])]
        u_only = [f"{r['corpus_id']}:{r['budget']}" for r in sub if not _is_vno(r["W2_cap160"]) and _is_vno(r["W2_uncapped"])]
        neither = [f"{r['corpus_id']}:{r['budget']}" for r in sub if not _is_vno(r["W2_cap160"]) and not _is_vno(r["W2_uncapped"])]
        cap_summary[label] = {
            "questions": len(sub),
            "cap160_verified_no": len(c_only) + len(both),
            "cap160_repos": sorted({r["source"] for r in sub if _is_vno(r["W2_cap160"])}),
            "uncapped_verified_no": len(u_only) + len(both),
            "uncapped_repos": sorted({r["source"] for r in sub if _is_vno(r["W2_uncapped"])}),
            "cap160_only_keys": c_only,
            "both_keys": both,
            "uncapped_only_keys": u_only,
            "neither_count": len(neither),
        }

    (out_dir / "cap-toggle-receipt.json").write_text(
        json.dumps(
            {
                "schema": "sixbit-cap-toggle/v1",
                "host": {"node": platform.node(), "machine": platform.machine(), "release": platform.release(), "python": platform.python_version()},
                "pinned_sha256": pinned_hashes,
                "limits": {"solve_wall_s": WALL_LIMIT_S, "replay_s": REPLAY_LIMIT_S, "mem_bytes": MEM_LIMIT_BYTES, "cores": 1},
                "summary": cap_summary,
                "questions": cap_rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # =========================================================================
    # Experiment B: Peel(2.0 s) -> Old Six-Bit(rem) Cascade vs Old Six-Bit(60 s) Alone (Stratum A 43 qs)
    # =========================================================================
    stratum_a_qs = [q for q in all_questions if q["stratum"] == "A_cap160"]
    print(f"\n=== EXPERIMENT B: Peel(2s)->Old Cascade vs Old Alone on {len(stratum_a_qs)} Stratum A questions ===", flush=True)
    cascade_rows: dict[str, dict[str, Any]] = {}
    for qi, q in enumerate(stratum_a_qs, 1):
        qkey = f"{q['corpus_id']}:{q['budget']}"

        # Arm 1: Old Six-Bit alone (60 s budget, isolated)
        r_old = run_old_job(q["programs"], q["rank"], q["budget"], solve_budget_s=WALL_LIMIT_S - 0.5, hard_timeout_s=WALL_LIMIT_S + 1.0)

        # Arm 2: Peel(2.0 s) -> Old Six-Bit(60.0 s - t_p1) Cascade
        r_p1 = run_peel_job(q["programs"], "W2_cap160", q["rank"], q["budget"], solve_budget_s=PASS1_TIMEOUT_S - 0.1, hard_timeout_s=PASS1_TIMEOUT_S)
        t_p1 = r_p1["solve_wall_seconds"]
        if r_p1["status"] == "UNSAT" and r_p1.get("replay_ok") is True:
            r_casc = {
                "cascade_path": "peel_hit",
                "status": "UNSAT",
                "replay_ok": True,
                "replay_seconds": r_p1["replay_seconds"],
                "replay_note": r_p1["replay_note"],
                "total_solve_wall_seconds": round(t_p1, 6),
                "pass1_peel": r_p1,
                "pass2_old": None,
                "peak_rss_bytes": r_p1["peak_rss_bytes"],
                "proof_bytes": r_p1["proof_bytes"],
                "nodes": r_p1["nodes"],
            }
        else:
            rem_s = max(0.5, WALL_LIMIT_S - t_p1)
            r_p2 = run_old_job(q["programs"], q["rank"], q["budget"], solve_budget_s=max(0.5, rem_s - 0.5), hard_timeout_s=rem_s + 1.0)
            r_casc = {
                "cascade_path": f"fallback_after_{r_p1['status'].lower()}",
                "status": r_p2["status"],
                "replay_ok": r_p2.get("replay_ok"),
                "replay_seconds": r_p2.get("replay_seconds"),
                "replay_note": r_p2.get("replay_note"),
                "total_solve_wall_seconds": round(t_p1 + r_p2["solve_wall_seconds"], 6),
                "pass1_peel": r_p1,
                "pass2_old": r_p2,
                "peak_rss_bytes": max(r_p1.get("peak_rss_bytes", 0), r_p2.get("peak_rss_bytes", 0)),
                "proof_bytes": r_p2.get("proof_bytes", 0),
                "nodes": r_p2.get("nodes", 0),
            }

        entry = {
            "experiment": "cascade_vs_old",
            "corpus_id": q["corpus_id"],
            "source": q["source"],
            "language": q["language"],
            "rank": q["rank"],
            "nullity": q["nullity"],
            "budget": q["budget"],
            "old_alone": r_old,
            "peel_cascade": r_casc,
        }
        cascade_rows[qkey] = entry
        log_row(entry)
        print(
            f"[B {qi:02d}/{len(stratum_a_qs)}] {qkey:8s} ({q['source']:8s} d={q['nullity']:2d}) | "
            f"old={r_old['status']:7s} ({r_old['solve_wall_seconds']:.2f}s) | "
            f"casc={r_casc['status']:7s} [{r_casc['cascade_path']}] ({r_casc['total_solve_wall_seconds']:.2f}s)",
            flush=True,
        )

    # Contradiction check across Cascade vs Old
    contradictions = []
    by_cid: dict[str, list[dict[str, Any]]] = {}
    for r in cascade_rows.values():
        by_cid.setdefault(r["corpus_id"], []).append(r)
    for cid, qlist in by_cid.items():
        yes_b = [x["budget"] for x in qlist for arm in ("old_alone", "peel_cascade") if x[arm].get("status") == "SAT" and x[arm].get("replay_ok") is True]
        no_b = [x["budget"] for x in qlist for arm in ("old_alone", "peel_cascade") if x[arm].get("status") == "UNSAT" and x[arm].get("replay_ok") is True]
        if yes_b and no_b and min(yes_b) <= max(no_b):
            contradictions.append({"corpus_id": cid, "yes": yes_b, "no": no_b})

    old_vno = [r for r in cascade_rows.values() if _is_vno(r["old_alone"])]
    casc_vno = [r for r in cascade_rows.values() if _is_vno(r["peel_cascade"])]
    old_vyes = [r for r in cascade_rows.values() if r["old_alone"].get("status") == "SAT" and r["old_alone"].get("replay_ok") is True]
    casc_vyes = [r for r in cascade_rows.values() if r["peel_cascade"].get("status") == "SAT" and r["peel_cascade"].get("replay_ok") is True]

    both_no = [r for r in cascade_rows.values() if _is_vno(r["old_alone"]) and _is_vno(r["peel_cascade"])]
    speedups_no = [
        r["old_alone"]["solve_wall_seconds"] / max(1e-6, r["peel_cascade"]["total_solve_wall_seconds"])
        for r in both_no
    ]
    all_speedups = [
        r["old_alone"]["solve_wall_seconds"] / max(1e-6, r["peel_cascade"]["total_solve_wall_seconds"])
        for r in cascade_rows.values()
    ]
    d07_54_ok = _is_vno(cascade_rows["D07:54"]["peel_cascade"])
    d07_55_ok = _is_vno(cascade_rows["D07:55"]["peel_cascade"])

    casc_summary = {
        "questions": len(cascade_rows),
        "contradictions": contradictions,
        "d07_54_regression_pass": d07_54_ok,
        "d07_55_regression_pass": d07_55_ok,
        "old_alone": {
            "verified_no": len(old_vno),
            "verified_yes": len(old_vyes),
            "total_solve_wall_s": round(sum(r["old_alone"]["solve_wall_seconds"] for r in cascade_rows.values()), 3),
            "no_solve_wall_sum_s": round(sum(r["old_alone"]["solve_wall_seconds"] for r in old_vno), 3),
            "median_no_solve_s": _median([r["old_alone"]["solve_wall_seconds"] for r in old_vno]),
            "p90_no_solve_s": _p90([r["old_alone"]["solve_wall_seconds"] for r in old_vno]),
            "max_rss_bytes": max(r["old_alone"]["peak_rss_bytes"] for r in cascade_rows.values()),
        },
        "peel_cascade": {
            "verified_no": len(casc_vno),
            "verified_yes": len(casc_vyes),
            "peel_hit_count": sum(1 for r in cascade_rows.values() if r["peel_cascade"]["cascade_path"] == "peel_hit"),
            "fallback_count": sum(1 for r in cascade_rows.values() if r["peel_cascade"]["cascade_path"] != "peel_hit"),
            "total_solve_wall_s": round(sum(r["peel_cascade"]["total_solve_wall_seconds"] for r in cascade_rows.values()), 3),
            "no_solve_wall_sum_s": round(sum(r["peel_cascade"]["total_solve_wall_seconds"] for r in casc_vno), 3),
            "median_no_solve_s": _median([r["peel_cascade"]["total_solve_wall_seconds"] for r in casc_vno]),
            "p90_no_solve_s": _p90([r["peel_cascade"]["total_solve_wall_seconds"] for r in casc_vno]),
            "max_rss_bytes": max(r["peel_cascade"]["peak_rss_bytes"] for r in cascade_rows.values()),
        },
        "matched_both_no": len(both_no),
        "median_paired_no_speedup": _median(speedups_no),
        "median_paired_all_speedup": _median(all_speedups),
        "losses_vs_old_no": [
            f"{r['corpus_id']}:{r['budget']}" for r in cascade_rows.values()
            if _is_vno(r["old_alone"]) and not _is_vno(r["peel_cascade"])
        ],
        "wins_over_old_no": [
            f"{r['corpus_id']}:{r['budget']}" for r in cascade_rows.values()
            if not _is_vno(r["old_alone"]) and _is_vno(r["peel_cascade"])
        ],
    }

    (out_dir / "cascade-receipt.json").write_text(
        json.dumps(
            {
                "schema": "sixbit-peel-cascade/v1",
                "host": {"node": platform.node(), "machine": platform.machine(), "release": platform.release(), "python": platform.python_version()},
                "pinned_sha256": pinned_hashes,
                "limits": {"total_solve_wall_s": WALL_LIMIT_S, "pass1_timeout_s": PASS1_TIMEOUT_S, "replay_s": REPLAY_LIMIT_S, "mem_bytes": MEM_LIMIT_BYTES, "cores": 1},
                "summary": casc_summary,
                "questions": cascade_rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n=== CAP TOGGLE SUMMARY ===")
    print(json.dumps(cap_summary, indent=2))
    print("\n=== CASCADE SUMMARY ===")
    print(json.dumps(casc_summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
