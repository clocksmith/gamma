#!/usr/bin/env python3
"""WMaxCDCL-PL (AAAI 2026 Certified Branch-and-Bound MaxSAT) arm on one question.

Uses the exact same forced-block-preprocessed WCNF encoding (`projects/sixbit-blind-encodings`)
as `cgss`, runs `wmaxcdcl-pl -disable-gpw -disable-LS -prooffile=proof.pbp f.wcnf`,
and writes `answer.json` (+ `dictionary.json` when optimal <= K).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAMMA_ROOT = HERE.parents[2]
sys.path.insert(0, str(GAMMA_ROOT / "projects/sixbit-blind-encodings"))
from sbenc.instance import analyze, feasible  # noqa: E402
from sbenc.encode import Options, build, write_wcnf  # noqa: E402

V3_ROOT = Path(os.environ.get("SIXBIT_V3_ROOT", "/home/x/deco-scratch/sixbit-v3"))
WMAX_BIN = V3_ROOT / "tools/wmaxcdcl-pl"


def read_wmax_assignment(log_path: Path, n_vars: int) -> set[int]:
    """Parse WMaxCDCL `v 01010...` bitstring assignment line (1-indexed positive vars)."""
    pos: set[int] = set()
    v_lines = [l.strip() for l in log_path.read_text(errors="replace").splitlines() if l.startswith("v ")]
    if not v_lines:
        return pos
    bits = "".join(l[2:].strip().replace(" ", "") for l in v_lines[-1:])
    if set(bits) <= {"0", "1"}:
        for idx, ch in enumerate(bits, start=1):
            if ch == "1":
                pos.add(idx)
    else:
        for tok in v_lines[-1][2:].split():
            try:
                v = int(tok)
                if v > 0:
                    pos.add(v)
            except ValueError:
                pass
    return pos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("out")
    ap.add_argument("--wall", type=float, required=True)
    a = ap.parse_args()
    t0 = time.time()
    left = lambda: a.wall - (time.time() - t0)  # noqa: E731
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    q = json.loads(Path(a.question).read_text(encoding="utf-8"))
    files, K = q["programs"], int(q["budget"])
    L = 160 if q["rule"] == "W2_cap160" else None
    ans = {
        "arm": "wmaxcdcl-pl",
        "config": "aaai26-veripb2",
        "rule": q["rule"],
        "budget": K,
        "answer": None,
        "evidence": None,
        "notes": [],
    }

    def save() -> int:
        ans["solve_wall_s"] = round(time.time() - t0, 3)
        (out / "answer.json").write_text(json.dumps(ans))
        return 0

    an = analyze(files, L)
    if not feasible(an):
        ans["notes"].append("encoder: statically infeasible")
        ans.update(answer="no", evidence="static_infeasible")
        return save()

    model = build(an)
    st = write_wcnf(model, Options(), str(out / "f.wcnf"))
    ans["encode_s"] = round(time.time() - t0, 3)
    ans["encoding"] = st
    proof = out / "proof.pbp"
    log = out / "solver.log"
    cmd = [str(WMAX_BIN), "-disable-gpw", "-disable-LS", f"-prooffile={proof}", str(out / "f.wcnf")]
    ans["command"] = cmd
    try:
        with open(log, "w") as fh:
            p = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=max(1.0, left() - 1.0))
        ans["solver_exit"] = p.returncode
    except subprocess.TimeoutExpired:
        ans["notes"].append("solver cut off at the wall limit")
        return save()

    lines = log.read_text(errors="replace").splitlines()
    status = [l.strip() for l in lines if l.startswith("s ")]
    objs = [int(l.split()[1]) for l in lines if l.startswith("o ") and len(l.split()) >= 2]
    ans["status"] = status[-1] if status else None
    ans["best_objective"] = min(objs) if objs else None
    pos = read_wmax_assignment(log, model.n_vars)
    D = sorted(model.strings[v] for v in pos if v in model.strings)

    if ans["status"] == "s OPTIMUM FOUND" and ans["best_objective"] is not None:
        if ans["best_objective"] <= K and len(D) <= K:
            ans.update(answer="yes", evidence="dictionary", dictionary_len=len(D))
            (out / "dictionary.json").write_text(json.dumps(D, ensure_ascii=False))
        elif ans["best_objective"] > K:
            ans.update(answer="no", evidence="optimum", claimed_optimum=ans["best_objective"])
    return save()


if __name__ == "__main__":
    raise SystemExit(main())
