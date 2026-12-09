"""Arm definitions: how each arm solves one question and how its answer is checked.

Every solve and check goes through limits.run_limited (same core pinning, wall limit, cgroup memory).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from limits import run_limited

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("SIXBIT_V2_ROOT", "/home/x/deco-scratch/sixbit-v2"))
TOOLS = ROOT / "tools"
VERIPB = TOOLS / "VeriPB/target/release/veripb"
ROUNDINGSAT = TOOLS / "roundingsat/build_v2/roundingsat"
CGSS_PY = TOOLS / "venv-cgss/bin/python"
CGSS_RC2 = TOOLS / "certified-cgss/examples/rc2.py"
PY = sys.executable


def _q(question):
    return json.loads(Path(question).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------ Six-Bit
def sixbit_solve(job, jd, core, wall_s, mem):
    return run_limited([PY, "-B", HERE / "sixbit_arm.py", job["question"], jd, "--wall", wall_s,
                        "--config", job["config"]], core=core, wall_s=wall_s, mem_bytes=mem)


def sixbit_check(job, jd, core, wall_s, mem, veripb_for_sixbit):
    r = run_limited([PY, "-B", HERE / "check_sixbit.py", job["question"], jd], core=core, wall_s=wall_s, mem_bytes=mem)
    try:
        c = json.loads((r["stdout"] or "").strip().splitlines()[-1])
    except Exception:
        c = {"accepted": False, "error": "checker produced no verdict"}
    rec = {"answer": c.get("answer"), "cert_A": bool(c.get("accepted")), "proof_bytes": c.get("proof_bytes"),
           "check_wall_s": r["wall_s"], "check": c, "cert_B": False, "veripb_proof_bytes": None}
    if rec["answer"] == "yes":
        rec["cert_B"] = rec["cert_A"]          # dictionaries are checked the same way for every arm
    elif rec["answer"] == "no" and rec["cert_A"] and veripb_for_sixbit:
        rec.update(sixbit_veripb(job, jd, core, wall_s, mem))
    return rec


def sixbit_veripb(job, jd, core, wall_s, mem):
    """Scorecard B: translate a rank or defect-tree certificate and check it with VeriPB."""
    ans = json.loads((jd / "answer.json").read_text())
    q = _q(job["question"])
    if ans.get("evidence") == "block_rank":
        from check_sixbit import FIELDS, rank_in
        p, b = max(FIELDS, key=lambda f: rank_in(q["programs"], *f))
        cert = {"schema": "bits-rank/v1", "rule": q["rule"], "prime": p, "base": b, "refutes": q["budget"]}
    else:
        cert = json.loads((jd / "certificate.json").read_text())
        if cert.get("schema") != "bits-defect-tree/v1":
            return {"veripb_B": "not translatable: " + str(cert.get("schema"))}
    (jd / "b-cert.json").write_text(json.dumps(cert))
    (jd / "b-inst.json").write_text(json.dumps({"programs": q["programs"]}))
    extra = ["--no-cap"] if q["rule"] == "W2_uncapped" else []
    t = run_limited([PY, "-B", HERE.parent / "veripb_export/sixbit_veripb.py", jd / "b-inst.json", jd / "b-cert.json",
                     jd / "b.opb", jd / "b.pbp", "--max-subspaces", 100000, *extra],
                    core=core, wall_s=wall_s, mem_bytes=mem)
    try:
        st = json.loads((t["stdout"] or "").strip().splitlines()[-1])
    except Exception:
        st = {"aborted": "translator produced no stats"}
    if "aborted" in st or not (jd / "b.pbp").exists():
        return {"veripb_B": "translation stopped", "translator": st}
    v = run_limited([VERIPB, jd / "b.opb", jd / "b.pbp"], core=core, wall_s=wall_s, mem_bytes=mem)
    ok = v["exit"] == 0 and "UNSAT" in (v["stdout"] or "")
    return {"cert_B": ok, "veripb_proof_bytes": (jd / "b.pbp").stat().st_size, "veripb_B_wall_s": v["wall_s"],
            "translator": st}


# ------------------------------------------------------------------------------------- baselines
def _baseline(solver, no_proof):
    def solve(job, q, jd, core, wall_s, mem):
        cmd = [PY, "-B", HERE / "baseline_arm.py", job["question"], jd, "--solver", solver, "--config",
               job["config"], "--wall", wall_s]
        if no_proof:
            cmd.append("--no-proof")
        return run_limited(cmd, core=core, wall_s=wall_s, mem_bytes=mem)

    def check(job, q, jd, core, wall_s, mem):
        if not (jd / "answer.json").exists():
            return {"answer": None, "cert_A": False, "cert_B": False, "claim": False}
        r = run_limited([PY, "-B", HERE / "check_baseline.py", job["question"], jd], core=core, wall_s=wall_s,
                        mem_bytes=mem)
        try:
            c = json.loads((r["stdout"] or "").strip().splitlines()[-1])
        except Exception:
            c = {"accepted": False, "error": "checker produced no verdict", "stderr": r["stderr_tail"]}
        ans = json.loads((jd / "answer.json").read_text())
        ok = bool(c.get("accepted"))
        return {"answer": ans.get("answer"), "cert_A": ok, "cert_B": ok, "claim": bool(c.get("claim")),
                "proof_bytes": c.get("proof_bytes"), "veripb_proof_bytes": c.get("proof_bytes") if ok else None,
                "check_wall_s": r["wall_s"], "check_killed": r["killed"], "check": c,
                "solver_answer": {k: ans.get(k) for k in ("status", "best_objective", "encode_s", "notes")}}
    return solve, check


BASELINES = {"roundingsat": _baseline("rs", False), "cgss": _baseline("cgss", False),
             "roundingsat-nolog": _baseline("rs", True), "cgss-nolog": _baseline("cgss", True)}


def run_and_check(job, jd, *, core, wall_s, solve_mem, check_wall_s, check_mem, veripb_for_sixbit=False):
    q = _q(job["question"])
    rec = {"set": q["set"], "group": q["group"], "rule": q["rule"], "budget": q["budget"]}
    if job["arm"] == "sixbit":
        s = sixbit_solve(job, jd, core, wall_s, solve_mem)
        rec.update(solve_wall_s=s["wall_s"], peak_rss_bytes=s["peak_rss_bytes"], solve_exit=s["exit"],
                   killed=s["killed"])
        if (jd / "answer.json").exists():
            rec.update(sixbit_check(job, jd, core, check_wall_s, check_mem, veripb_for_sixbit))
            rec["claim"] = rec.get("answer") is not None
        else:
            rec.update(answer=None, cert_A=False, cert_B=False)
        return rec
    solve, check = BASELINES[job["arm"]]
    s = solve(job, q, jd, core, wall_s, solve_mem)
    rec.update(solve_wall_s=s["wall_s"], peak_rss_bytes=s["peak_rss_bytes"], solve_exit=s["exit"], killed=s["killed"])
    rec.update(check(job, q, jd, core, check_wall_s, check_mem))
    return rec
