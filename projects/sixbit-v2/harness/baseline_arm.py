#!/usr/bin/env python3
"""Baseline arms on one question: blind encoding (projects/sixbit-blind-encodings) + RoundingSat or CGSS.

    python3 -B baseline_arm.py QUESTION.json OUT_DIR --solver rs|cgss --config NAME --wall S [--no-proof]

Everything (encoding, solving, decoding) runs in this process tree, so the caller's limits cover it all.
Writes OUT_DIR/answer.json, and dictionary.json for a yes. The proof (when logged) and the encoded
formula stay in OUT_DIR for the checker, which deletes them after hashing.

RoundingSat gets the decision question: the OPB holds the budget sum x <= K. "no" = UNSATISFIABLE.
CGSS gets the optimisation question (WCNF has no budget, as the blind encoder documents):
"yes" when its optimum <= K, "no" when its optimum > K. A run cut off before it finishes answers nothing.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "sixbit-blind-encodings"))
from sbenc.instance import analyze, feasible  # noqa: E402
from sbenc.encode import Options, build, write_opb, write_wcnf  # noqa: E402
from sbenc.cli import read_assignment  # noqa: E402

ROOT = Path(os.environ.get("SIXBIT_V2_ROOT", "/home/x/deco-scratch/sixbit-v2"))
TOOLS = ROOT / "tools"
RS = TOOLS / "roundingsat/build_v2/roundingsat"
CGSS_PY = TOOLS / "venv-cgss/bin/python"
CGSS_RC2 = TOOLS / "certified-cgss/examples/rc2.py"

# Four configurations per solver (PROTOCOL.md §5). All CGSS configurations use WCE: its non-WCE paths
# (-lxm, -lxam) wrote proofs VeriPB 2.3.0 rejected on a 5-file toy, and PMRES (-P) has no proof logging.
CONFIGS = {
    "rs": {
        "dec": {"objective": False, "args": []},
        "dec-nolp": {"objective": False, "args": ["--lp=0"]},
        "opt": {"objective": True, "args": []},
        "opt-cg": {"objective": True, "args": ["--opt-mode=coreguided"]},
    },
    "cgss": {
        "wce-ss16-eq": ["-lxamW", "-T", "1,16", "-E", "50,50"],
        "wce": ["-lxamW"],
        "wce-noss": ["-lxamWn"],
        "wce-nostrat": ["-xamW"],
    },
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("out")
    ap.add_argument("--solver", choices=("rs", "cgss"), required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--wall", type=float, required=True)
    ap.add_argument("--no-proof", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    left = lambda: a.wall - (time.time() - t0)  # noqa: E731
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    q = json.loads(Path(a.question).read_text(encoding="utf-8"))
    files, K = q["programs"], q["budget"]
    L = 160 if q["rule"] == "W2_cap160" else None
    ans = {"arm": a.solver + ("-nolog" if a.no_proof else ""), "config": a.config, "rule": q["rule"],
           "budget": K, "answer": None, "evidence": None, "notes": []}

    def save():
        ans["solve_wall_s"] = round(time.time() - t0, 3)
        (out / "answer.json").write_text(json.dumps(ans))

    an = analyze(files, L)
    if not feasible(an):
        ans["notes"].append("encoder: statically infeasible (no dictionary of any size)")
        ans.update(answer="no", evidence="static_infeasible")
        return save()
    model = build(an)
    if a.solver == "rs":
        cfg = CONFIGS["rs"][a.config]
        st = write_opb(model, Options(K=K, objective=cfg["objective"]), str(out / "f.opb"))
    else:
        st = write_wcnf(model, Options(), str(out / "f.wcnf"))
    ans["encode_s"] = round(time.time() - t0, 3)
    ans["encoding"] = st
    proof = out / "proof.pbp"
    log = out / "solver.log"
    if a.solver == "rs":
        cmd = [str(RS), str(out / "f.opb"), "--print-sol=1", f"--time-limit={max(1.0, left() - 2):.1f}",
               *cfg["args"]]
        if not a.no_proof:
            cmd.append(f"--proof-log={proof}")
    else:
        cmd = [str(CGSS_PY), str(CGSS_RC2), *CONFIGS["cgss"][a.config], "-vv", str(out / "f.wcnf")]
        if not a.no_proof:
            cmd.append(str(proof))
    ans["command"] = cmd
    try:
        with open(log, "w") as fh:
            p = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=max(1.0, left() - 1))
        ans["solver_exit"] = p.returncode
    except subprocess.TimeoutExpired:
        ans["notes"].append("solver cut off at the wall limit")
        return save()
    status = [l.strip() for l in open(log, errors="replace") if l.startswith("s ")]
    objs = [int(l.split()[1]) for l in open(log, errors="replace") if l.startswith("o ")]
    ans["status"] = status[-1] if status else None
    ans["best_objective"] = min(objs) if objs else None
    pos = read_assignment(log)
    D = sorted(model.strings[v] for v in pos if v in model.strings)
    if a.solver == "rs":
        if ans["status"] == "s UNSATISFIABLE":
            ans.update(answer="no", evidence="unsat")
        elif ans["status"] in ("s SATISFIABLE", "s OPTIMUM FOUND") and len(D) <= K:
            ans.update(answer="yes", evidence="dictionary", dictionary_len=len(D))
    else:
        if ans["status"] == "s OPTIMUM FOUND" and ans["best_objective"] is not None:
            if ans["best_objective"] <= K and len(D) <= K:
                ans.update(answer="yes", evidence="dictionary", dictionary_len=len(D))
            elif ans["best_objective"] > K:
                ans.update(answer="no", evidence="optimum", claimed_optimum=ans["best_objective"])
    if ans["answer"] == "yes":
        (out / "dictionary.json").write_text(json.dumps(D, ensure_ascii=False))
    return save()


if __name__ == "__main__":
    main()
