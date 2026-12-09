#!/usr/bin/env python3
"""Qualify the baseline proof pipelines: valid proofs accepted, corrupted or mismatched ones rejected.

    python3 -B qualify_baselines.py QUESTIONS_DIR OUT_DIR [--n 20]

For each small corpus with an exhaustive minimum m (questions K = m-1 and K = m):
  RoundingSat, decision K = m-1 (UNSAT):  proof accepted; proof truncated to 70% rejected;
      one derivation line deleted rejected; the same proof against the K = m formula (satisfiable) rejected.
  CGSS, optimisation: proof accepted with lower bound m; truncated rejected; one line deleted rejected;
      a proof whose claimed optimum was edited to m+1 rejected.
"""
import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import baseline_arm as BA  # noqa: E402
from check_baseline import VERIPB2, VERIPB3  # noqa: E402
from sbenc.instance import analyze  # noqa: E402
from sbenc.encode import Options, build, write_opb, write_wcnf  # noqa: E402


def veripb3(opb, pbp):
    p = subprocess.run([str(VERIPB3), str(opb), str(pbp)], capture_output=True, text=True, timeout=600)
    return p.returncode == 0 and "s VERIFIED UNSATISFIABLE" in p.stdout + p.stderr


def veripb2(wcnf, pbp):
    p = subprocess.run([str(VERIPB2), "--wcnf", str(wcnf), str(pbp)], capture_output=True, text=True, timeout=600)
    t = p.stdout + p.stderr
    m = re.search(r"s VERIFIED BOUNDS (\d+) <= obj", t)
    return (p.returncode == 0 and "Verification succeeded" in t), (int(m.group(1)) if m else None)


def corrupt_truncate(src, dst):
    lines = src.read_text().splitlines(keepends=True)
    dst.write_text("".join(lines[: max(3, int(len(lines) * 0.7))]))


def corrupt_delete(src, dst, rng):
    lines = src.read_text().splitlines(keepends=True)
    idx = [i for i, l in enumerate(lines) if l.startswith(("pol ", "p ", "u ", "rup ", "red ", "ia ", "a "))]
    if not idx:
        return False
    del lines[rng.choice(idx)]
    dst.write_text("".join(lines))
    return True


def main():
    qdir, out = Path(sys.argv[1]), Path(sys.argv[2])
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 20
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261208)
    groups = sorted({p.name.split(".")[0] for p in qdir.glob("*.json")})[:n]
    tally = {}

    def mark(key, ok):
        tally.setdefault(key, [0, 0])
        tally[key][0 if ok else 1] += 1

    for g in groups:
        qs = sorted(qdir.glob(f"{g}.*.json"), key=lambda p: int(p.name.split(".")[-2]))
        q = json.loads(qs[0].read_text())
        m = q["exhaustive_minimum"]
        files = q["programs"]
        d = out / g
        d.mkdir(exist_ok=True)
        model = build(analyze(files, 160))
        write_opb(model, Options(K=m - 1, objective=False), str(d / "km1.opb"))
        write_opb(model, Options(K=m, objective=False), str(d / "km.opb"))
        write_wcnf(model, Options(), str(d / "f.wcnf"))
        if m - 1 >= 1:
            subprocess.run([str(BA.RS), str(d / "km1.opb"), f"--proof-log={d / 'rs.pbp'}"], capture_output=True)
            mark("rs valid accepted", veripb3(d / "km1.opb", d / "rs.pbp"))
            corrupt_truncate(d / "rs.pbp", d / "rs-trunc.pbp")
            mark("rs truncated rejected", not veripb3(d / "km1.opb", d / "rs-trunc.pbp"))
            if corrupt_delete(d / "rs.pbp", d / "rs-del.pbp", rng):
                mark("rs line-deleted rejected", not veripb3(d / "km1.opb", d / "rs-del.pbp"))
            mark("rs proof vs satisfiable formula rejected", not veripb3(d / "km.opb", d / "rs.pbp"))
        subprocess.run([str(BA.CGSS_PY), str(BA.CGSS_RC2), *BA.CONFIGS["cgss"]["wce-ss16-eq"], str(d / "f.wcnf"),
                        str(d / "cg.pbp")], capture_output=True)
        ok, lb = veripb2(d / "f.wcnf", d / "cg.pbp")
        mark("cgss valid accepted with lb = minimum", ok and lb == m)
        corrupt_truncate(d / "cg.pbp", d / "cg-trunc.pbp")
        mark("cgss truncated rejected", not veripb2(d / "f.wcnf", d / "cg-trunc.pbp")[0])
        if corrupt_delete(d / "cg.pbp", d / "cg-del.pbp", rng):
            mark("cgss line-deleted rejected", not veripb2(d / "f.wcnf", d / "cg-del.pbp")[0])
        txt = (d / "cg.pbp").read_text()
        bad = re.sub(r"(conclusion BOUNDS )(\d+)", lambda mm: mm.group(1) + str(m + 1), txt)
        if bad != txt:
            (d / "cg-bound.pbp").write_text(bad)
            mark("cgss over-claimed bound rejected", not veripb2(d / "f.wcnf", d / "cg-bound.pbp")[0])
        else:
            mark("cgss proof has no BOUNDS conclusion to edit", False)
    res = {"groups": len(groups), "tally": {k: {"pass": v[0], "fail": v[1]} for k, v in sorted(tally.items())}}
    (out / "qualification.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
