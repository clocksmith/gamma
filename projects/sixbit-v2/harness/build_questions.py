#!/usr/bin/env python3
"""Write one JSON file per question (PROTOCOL.md §4) into OUT_DIR/<set>/<group>.<rule>.<K>.json.

    python3 -B build_questions.py OUT_DIR [--holdout HOLDOUT.json] [--three three-0.186.0.tgz]

Sets: DEV (H01-H08), A08, B1, TB, and HOLDOUT when its suite file is given.
Every question file holds {"set", "group", "rule", "budget", "programs", "sha256": [...]}.
"""
import argparse
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIT = HERE.parents[1] / "algorithm_solver/literals"
sys.path.insert(0, str(LIT / "sixbit-peel-v1"))
RULES = ("W2_cap160", "W2_uncapped")


def rank_alpha(programs):
    from build_disjoint_suite import rank_summary
    r, a, _ = rank_summary(programs)
    return r, a


def emit(out, set_, group, rule, K, programs):
    d = out / set_
    d.mkdir(parents=True, exist_ok=True)
    q = {"set": set_, "group": group, "rule": rule, "budget": K, "programs": programs,
         "sha256": [hashlib.sha256(p.encode("utf-8")).hexdigest() for p in programs]}
    (d / f"{group}.{rule}.{K}.json").write_text(json.dumps(q, ensure_ascii=False))
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--holdout")
    ap.add_argument("--three")
    a = ap.parse_args()
    out = Path(a.out)
    n = {}
    # DEV
    hard = json.loads((LIT / "capacity-hybrid-certificate-v1/instances-hard.json").read_text())["corpora"]
    n["DEV"] = 0
    for g in [f"H{i:02d}" for i in range(1, 9)]:
        progs = hard[g]["programs"]
        r, al = rank_alpha(progs)
        for rule in RULES:
            for K in (r, r + 1, r + 2):
                if 1 <= K < al:
                    n["DEV"] += emit(out, "DEV", g, rule, K, progs)
    # A08
    a08 = json.loads((LIT / "capacity-deficit-race-v1/instances-a.json").read_text())["corpora"]["A08"]["programs"]
    n["A08"] = sum(emit(out, "A08", "A08", "W2_cap160", K, a08) for K in range(67, 73))
    n["A08"] += sum(emit(out, "A08", "A08", "W2_uncapped", K, a08) for K in range(67, 72))
    # B1
    if a.three:
        meta = json.loads((LIT / "capacity-deficit-race-v1/instances-b.json").read_text())["corpora"]["B1"]
        tf = tarfile.open(a.three)
        progs = []
        for f in meta["files"]:
            data = tf.extractfile("package/" + f["path"]).read()
            if hashlib.sha256(data).hexdigest() != f["sha256"]:
                raise SystemExit(f"digest mismatch {f['path']}")
            progs.append(data.decode("utf-8"))
        n["B1"] = sum(emit(out, "B1", "B1", rule, K, progs) for rule in RULES for K in (109, 110))
    # TB
    disj = json.loads((LIT / "sixbit-peel-v1/instances-disjoint.json").read_text())["corpora"]
    md = json.loads((LIT / "sixbit-multidomain-v1/instances-multidomain.json").read_text())
    md = md.get("corpora", md)
    n["TB"] = 0
    for g in ("D02", "D07", "D10", "D11", "U01"):
        for rule in RULES:
            for K in disj[g]["budgets"]:
                n["TB"] += emit(out, "TB", g, rule, K, disj[g]["programs"])
    for g in ("M01", "M13"):
        for rule in RULES:
            for K in md[g]["budgets"]:
                n["TB"] += emit(out, "TB", g, rule, K, md[g]["programs"])
    # HOLDOUT
    if a.holdout:
        h = json.loads(Path(a.holdout).read_text())["corpora"]
        n["HOLDOUT"] = sum(emit(out, "HOLDOUT", g, rule, K, c["programs"])
                           for g, c in sorted(h.items()) for rule in RULES for K in c["budgets"])
    print(json.dumps(n))


if __name__ == "__main__":
    main()
