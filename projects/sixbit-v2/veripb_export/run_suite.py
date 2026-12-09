#!/usr/bin/env python3
"""Translate every suite certificate and check it with VeriPB; score acceptance against expectation.

    python3 -B run_suite.py SUITE_DIR VERIPB_BIN [--timeout S]

Writes SUITE_DIR/results.jsonl and prints a summary. Exit 1 if any certificate expected to be
accepted is rejected, or any certificate expected to be rejected is accepted.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sixbit_veripb  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("suite")
    ap.add_argument("veripb")
    ap.add_argument("--timeout", type=float, default=60.0)
    a = ap.parse_args()
    suite = Path(a.suite)
    cases = json.loads((suite / "suite.json").read_text())["cases"]
    work = suite / "work"
    work.mkdir(exist_ok=True)
    res, tally, bad = [], Counter(), []
    for c in cases:
        inst = json.loads((suite / f"{c['id']}.json").read_text())
        cert = json.loads((suite / f"{c['id']}.{c['label']}.cert.json").read_text())
        opb = work / f"{c['id']}.{c['label']}.opb"
        pbp = work / f"{c['id']}.{c['label']}.pbp"
        row = dict(c)
        t0 = time.perf_counter()
        try:
            row["stats"] = sixbit_veripb.translate(inst["programs"], cert, opb, pbp)
            row["translate_s"] = round(time.perf_counter() - t0, 4)
            t1 = time.perf_counter()
            p = subprocess.run([a.veripb, str(opb), str(pbp)], capture_output=True, text=True, timeout=a.timeout)
            row["veripb_s"] = round(time.perf_counter() - t1, 4)
            row["veripb_exit"] = p.returncode
            row["accepted"] = p.returncode == 0 and "UNSAT" in p.stdout + p.stderr
            row["veripb_tail"] = (p.stdout + p.stderr).strip().splitlines()[-3:]
        except subprocess.TimeoutExpired:
            row["accepted"], row["veripb_exit"] = False, "timeout"
        except Exception as exc:                       # translator crash counts as no proof
            row["accepted"], row["translator_error"] = False, repr(exc)[:300]
        exp = c["expect_accept"]
        verdict = "unscored" if exp is None else ("ok" if row["accepted"] == exp else "MISMATCH")
        row["verdict"] = verdict
        tally[(c["label"], exp, row["accepted"])] += 1
        if verdict == "MISMATCH":
            bad.append(row)
        res.append(row)
    with open(suite / "results.jsonl", "w") as f:
        for r in res:
            f.write(json.dumps(r) + "\n")
    print(json.dumps({"veripb_sha256": hashlib.sha256(Path(a.veripb).read_bytes()).hexdigest(),
                      "tally": {f"{k[0]}|expect={k[1]}|accepted={k[2]}": v for k, v in sorted(tally.items(), key=str)},
                      "mismatches": len(bad)}, indent=1))
    for r in bad[:10]:
        print("MISMATCH", r["id"], r["label"], r.get("translator_error"), r.get("veripb_tail"), r["programs"] if "programs" in r else "")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
