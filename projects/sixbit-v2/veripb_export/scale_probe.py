#!/usr/bin/env python3
"""Measure how the faithful VeriPB translation grows with the dimension it must certify.

Series: the six A08 files truncated to their first L code points, for increasing L. For each prefix
corpus, translate the rank certificate (refutes rank-1) and check it with VeriPB. A subspace limit
stops the translation; the probe records the dimension at which it stopped.
Then the full A08 rank certificate (refutes 66) and the stored 12-node tree (refutes 70) are attempted
under the same limit.

    python3 -B scale_probe.py A08_JSON A08_TREE_JSON VERIPB OUT_DIR [--limit N]
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sixbit_veripb as T  # noqa: E402


def rank_of(programs, prime, base):
    m = T.Model(programs, prime, base)
    return len(T.rref(m.block_vec, prime)[0])


def attempt(programs, cert, out, veripb, limit, label):
    opb, pbp = out / f"{label}.opb", out / f"{label}.pbp"
    t0 = time.perf_counter()
    st = T.translate(programs, cert, opb, pbp, max_subspaces=limit)
    row = {"label": label, "refutes": cert["refutes"], "translate_s": round(time.perf_counter() - t0, 3), **st}
    if "aborted" not in st:
        t1 = time.perf_counter()
        p = subprocess.run([veripb, str(opb), str(pbp)], capture_output=True, text=True, timeout=3600)
        row.update(veripb_s=round(time.perf_counter() - t1, 3), accepted=p.returncode == 0 and "UNSAT" in p.stdout)
        pbp.unlink()
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a08")
    ap.add_argument("tree")
    ap.add_argument("veripb")
    ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=300_000)
    ap.add_argument("--a08-limit", type=int, default=2_000, help="subspace limit for the full A08 attempts")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    programs = json.loads(Path(a.a08).read_text())["corpora"]["A08"]["programs"]
    tree = json.loads(Path(a.tree).read_text())
    prime, base = tree["prime"], tree["base"]
    rows = []
    for L in (8, 10, 12, 13, 14, 15, 16, 18, 20):
        progs = sorted({p[:L] for p in programs})
        r = rank_of(progs, prime, base)
        if r < 1:
            continue
        cert = {"schema": "bits-rank/v1", "rule": "W2", "prime": prime, "base": base, "refutes": r - 1}
        row = attempt(progs, cert, out, a.veripb, a.limit, f"prefix{L}")
        row["prefix"] = L
        rows.append(row)
        print(json.dumps(row), flush=True)
        if "aborted" in row:
            break
    r = rank_of(programs, prime, base)
    for label, cert in (("a08-rank", {"schema": "bits-rank/v1", "rule": "W2", "prime": prime, "base": base, "refutes": r - 1}),
                        ("a08-tree70", tree)):
        row = attempt(programs, cert, out, a.veripb, a.a08_limit, label)
        rows.append(row)
        print(json.dumps(row), flush=True)
    (out / "scale-probe.json").write_text(json.dumps({"limit": a.limit, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
