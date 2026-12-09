#!/usr/bin/env python3
"""Build the translator validation suite: small corpora with Six-Bit certificates and exhaustive minima.

For each corpus the suite holds
  * a rank certificate (bits-rank/v1) refuting rank-1, when rank >= 1,
  * Six-Bit's own defect-tree certificate (bits-defect-tree/v1) from capacity-ladder-v1/ladder.py, when
    the ladder emits one, and
  * deliberately corrupted copies, each of which claims something false or breaks a step:
      over_budget   refutes the exhaustive minimum itself (a feasible budget) - must be rejected
      rank_plus     rank certificate refuting rank (one too many) where min == rank - must be rejected
      drop_child    defect tree with one child removed from a branching node
      leaf_moved    defect tree whose leaf position is moved to an offset that a cover inside the space reaches
      kernel_row    defect tree with one kernel coordinate changed
Ground truth comes from capacity-complexity-v1/evaluate.py (exhaustive minimum under W2).

    python3 -B build_suite.py OUT_DIR [SEED]
"""
import copy
import importlib.util
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIT = HERE.parents[1] / "algorithm_solver/literals"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sys.path.insert(0, str(LIT / "capacity-ladder-v1"))
ladder = load("ladder", LIT / "capacity-ladder-v1/ladder.py")
exhaustive = load("cx_evaluate", LIT / "capacity-complexity-v1/evaluate.py")
VI = load("vi", LIT / "capacity-hybrid-certificate-v1/verify_independent.py")

GADGETS = [
    ["axcy", "cyax", "aycx", "cxay"],
    ["xpq", "ypq"],
    ["abd", "abe", "fbd"],
    ["pxqy", "qypx", "pyqx", "qxpy"],
    ["abd", "abpxqy", "qypxbd", "abpyqx", "qxpybd"],
]


def corpora(seed):
    rng = random.Random(seed)
    for g in GADGETS:
        yield "gadget", g
    for _ in range(400):
        a = "abcdefpqxy"
        base = rng.choice(GADGETS)
        out = set(base)
        for _ in range(rng.randint(0, 3)):
            w = list(rng.choice(base))
            i = rng.randrange(len(w))
            op = rng.choice("smd")
            if op == "s":
                w[i] = rng.choice(a)
            elif op == "m":
                w.insert(i, rng.choice(a))
            elif len(w) > 2:
                del w[i]
            out.add("".join(w))
        yield "mutated", sorted(out)
    for _ in range(400):
        a = "abcdefghij"[: rng.randint(4, 8)]
        blocks = ["".join(rng.choice(a) for _ in range(rng.randint(1, 4))) for _ in range(rng.randint(2, 5))]
        yield "blocks", sorted({"".join(rng.choice(blocks) for _ in range(rng.randint(1, 3))) for _ in range(rng.randint(2, 5))})


def field_rank(progs, prime, base):
    letters = sorted(set("".join(progs)))
    col = {c: i for i, c in enumerate(letters)}
    rows = []
    for blk in VI.compute_forced_blocks_w2(progs):
        v, w = [0] * len(letters), 1
        for ch in blk:
            v[col[ch]] = (v[col[ch]] + w) % prime
            w = w * base % prime
        rows.append(v)
    return len(VI.rref_rows(rows, prime))


def main():
    out = Path(sys.argv[1])
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    out.mkdir(parents=True, exist_ok=True)
    cases, seen = [], set()
    for kind, progs in corpora(seed):
        key = tuple(progs)
        if key in seen or len(progs) < 2:
            continue
        seen.add(key)
        tokens = exhaustive.eligible(progs, "W2")
        try:
            truth = exhaustive.minimum(progs, tokens)[0]
        except Exception:
            continue
        if truth is None:
            continue
        r = ladder.analyze(progs, "W2", max_level=3)
        rank, cert = r["rank"], r.get("certificate")
        cid = f"c{len(cases):04d}"
        base = {"id": cid, "kind": kind, "programs": progs, "minimum": truth, "rank": rank}
        # rank certificate in the field where the ladder attains its rank
        prime, b = max(ladder.FIELDS, key=lambda f: field_rank(progs, *f))
        rank = field_rank(progs, prime, b)
        rank_cert = {"schema": "bits-rank/v1", "rule": "W2", "prime": prime, "base": b, "refutes": rank - 1}
        expect_rank_ok = rank - 1 < truth and rank >= 1
        items = []
        if rank >= 1:
            items.append(("rank", rank_cert, expect_rank_ok))
            bad = dict(rank_cert, refutes=truth)
            items.append(("over_budget_rank", bad, False))
            if truth == rank:
                items.append(("rank_plus", dict(rank_cert, refutes=rank), False))
        if cert:
            ok = True
            try:
                VI.verify_defect_tree_v1(progs, cert)
            except Exception:
                ok = False
            items.append(("tree", cert, ok))
            bad = copy.deepcopy(cert)
            branching = [i for i, n in enumerate(bad["nodes"]) if n["children"]]
            if branching:
                i = branching[0]
                bad["nodes"][i]["children"] = bad["nodes"][i]["children"][:-1]
                if bad["nodes"][i]["children"] != cert["nodes"][i]["children"]:
                    items.append(("drop_child", bad, False))
            bad = copy.deepcopy(cert)
            row = bad["kernel"][0]
            j = next(k for k, x in enumerate(row) if x)
            row[j] = (row[j] + 1) % bad["prime"]
            items.append(("kernel_row", bad, None))     # may or may not break the argument; recorded, not scored
            bad = copy.deepcopy(cert)
            bad["refutes"] = truth
            bad["nodes"][0]["spare"] = truth - rank
            items.append(("over_budget_tree", bad, False))
        if not items:
            continue
        (out / f"{cid}.json").write_text(json.dumps(base))
        for label, c, expect in items:
            (out / f"{cid}.{label}.cert.json").write_text(json.dumps(c))
            cases.append({"id": cid, "label": label, "expect_accept": expect, "minimum": truth, "rank": rank,
                          "refutes": c["refutes"]})
    (out / "suite.json").write_text(json.dumps({"seed": seed, "cases": cases}, indent=1))
    from collections import Counter
    print(len(seen), "corpora;", Counter((c["label"], c["expect_accept"]) for c in cases))


if __name__ == "__main__":
    main()
