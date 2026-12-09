#!/usr/bin/env python3
"""Check one baseline answer, then hash and delete the large intermediates.

    python3 -B check_baseline.py QUESTION.json OUT_DIR      -> prints {"accepted": bool, ...}

yes + dictionary            -> check_sixbit.check_dictionary (the same dictionary check for every arm)
no  + RoundingSat (logged)  -> VeriPB 3.0.2 on f.opb + proof.pbp must print "s VERIFIED UNSATISFIABLE"
                               (or, with an objective, "s VERIFIED BOUNDS INF <= obj <= INF")
no  + CGSS (logged)         -> VeriPB 2.3.0 --wcnf on f.wcnf + proof.pbp must print a verified lower bound > K
                               (certified-cgss writes proof format 2.0 with `e` steps, which VeriPB 3 rejects)
no  + any arm with --no-proof -> not certified; recorded as a claim
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_sixbit import check_dictionary  # noqa: E402

ROOT = Path(os.environ.get("SIXBIT_V2_ROOT", "/home/x/deco-scratch/sixbit-v2"))
VERIPB3 = ROOT / "tools/VeriPB/target/release/veripb"
VERIPB2 = ROOT / "tools/venv-veripb2/bin/veripb"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    q = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    keep = "--keep" in sys.argv
    ans = json.loads((out / "answer.json").read_text())
    K = q["budget"]
    t0 = time.perf_counter()
    res = {"answer": ans.get("answer"), "evidence": ans.get("evidence"), "accepted": False, "claim": False}
    proof = out / "proof.pbp"
    try:
        if ans.get("answer") == "yes":
            d = json.loads((out / "dictionary.json").read_text())
            res.update(accepted=check_dictionary(q["programs"], d, q["rule"]) and len(d) <= K,
                       dictionary_len=len(d), claim=True)
        elif ans.get("answer") == "no":
            res["claim"] = True
            if ans["arm"].endswith("-nolog") or not proof.exists():
                res["note"] = "no proof logged: claim only"
            elif ans["arm"] == "rs":
                p = subprocess.run([str(VERIPB3), str(out / "f.opb"), str(proof)], capture_output=True, text=True)
                tail = (p.stdout + p.stderr).strip().splitlines()[-3:]
                # decision OPB: "UNSATISFIABLE"; OPB with objective + budget: infeasible is "BOUNDS INF <= obj <= INF"
                res.update(accepted=p.returncode == 0 and any("s VERIFIED UNSATISFIABLE" in l
                                                              or "s VERIFIED BOUNDS INF <= obj <= INF" in l for l in tail),
                           veripb="3.0.2", veripb_tail=tail)
            elif ans["arm"] == "cgss":
                p = subprocess.run([str(VERIPB2), "--wcnf", str(out / "f.wcnf"), str(proof)],
                                   capture_output=True, text=True)
                text = p.stdout + p.stderr
                m = re.search(r"s VERIFIED BOUNDS (\d+) <= obj", text)
                lb = int(m.group(1)) if m else None
                res.update(accepted=p.returncode == 0 and "Verification succeeded" in text and lb is not None
                           and lb > K, lower_bound=lb, veripb="2.3.0.post1", veripb_tail=text.strip().splitlines()[-3:])
    except Exception as exc:
        res.update(accepted=False, error=repr(exc)[:300])
    res["check_s"] = round(time.perf_counter() - t0, 3)
    for name in ("proof.pbp", "f.opb", "f.wcnf", "solver.log"):
        f = out / name
        if f.exists():
            res[name + ".bytes"] = f.stat().st_size
            res[name + ".sha256"] = sha(f)
            if name == "proof.pbp":
                res["proof_bytes"] = f.stat().st_size
            if not keep and (name != "solver.log" or f.stat().st_size > 50 * 2**20):
                f.unlink()
    print(json.dumps(res))


if __name__ == "__main__":
    main()
