"""Encoding optimum == brute force on random tiny instances, through both solvers.

Run: python3 tests/test_small.py [--n 120] [--seed 1] [--proofs 20]
Solver paths come from SBENC_SOLVERS (default ~/.local/sixbit-blind-solvers).
Every solver answer is decoded and replayed with sbenc.reference; a sample of proofs is checked by VeriPB.
"""
import argparse, json, os, random, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from sbenc.instance import analyze, feasible
from sbenc.encode import Options, build, write_opb, write_wcnf, write_map
from sbenc.reference import brute_force_optimum, check_dictionary
from sbenc.cli import read_assignment

S = Path(os.environ.get("SBENC_SOLVERS", Path.home() / ".local/sixbit-blind-solvers"))
RS = S / "roundingsat/build/roundingsat"
VERIPB = S / "veripb/target/release/veripb"            # 3.0.2, for RoundingSat proofs
VERIPB2 = S / "veripb2-venv/bin/veripb"                  # 2.3.0 (archive), CGSS writes the older syntax
CGSS_PY = S / "cgss-venv/bin/python"
CGSS = S / "certified-cgss/examples/rc2.py"

CONFIGS = [
    dict(usage=True, cover_max=64, merge_max=0, amo=False),
    dict(usage=False, cover_max=0, merge_max=0, amo=False),
    dict(usage=True, cover_max=1000, merge_max=6, amo=True),
]


def status_cost(log):
    st, cost = None, None
    for line in log.splitlines():
        if line.startswith("s "):
            st = line[2:].strip()
        if line.startswith("o "):
            cost = int(line.split()[1])
    return st, cost


def solve(files, L, cfg, tmp, proof):
    an = analyze(files, L)
    model = build(an)
    opt = Options(usage=cfg["usage"], cover_max=cfg["cover_max"], merge_max=cfg["merge_max"])
    opb, wcnf = tmp / "m.opb", tmp / "m.wcnf"
    write_opb(model, opt, str(opb))
    write_wcnf(model, opt, str(wcnf), amo=cfg["amo"])
    res = {"_static_feasible": feasible(an)}
    for name, cmd, pf, chk in (
        ("roundingsat", [str(RS), str(opb), "--print-sol=1"], tmp / "rs.pbp", [str(VERIPB), str(opb)]),
        ("cgss", [str(CGSS_PY), str(CGSS), "-lxamW", "-T", "1,16", "-E", "50,50", "-vvv", str(wcnf)],
         tmp / "cg.pbp", [str(VERIPB2), "--wcnf", str(wcnf)]),
    ):
        if proof:
            cmd = cmd + ([f"--proof-log={pf}"] if name == "roundingsat" else [str(pf)])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        out = proc.stdout
        st, cost = status_cost(out)
        r = {"status": st, "cost": cost, "crash": proc.returncode not in (0, 10, 20, 30)}
        if st == "OPTIMUM FOUND":
            (tmp / "log").write_text(out)
            pos = read_assignment(tmp / "log")
            D = [model.strings[v] for v in pos if v in model.strings]
            r["replay"] = check_dictionary(files, D, L)
            r["size"] = len(D)
        if proof:
            v = subprocess.run(chk + [str(pf)], capture_output=True, text=True, timeout=300)
            r["veripb"] = [l for l in v.stdout.splitlines() if l.startswith("s ")]
        res[name] = r
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--proofs", type=int, default=20)
    ap.add_argument("--maxlen", type=int, default=6)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    fails, done, proofs_ok, infeasible, cgss_crash_infeasible = 0, 0, 0, 0, 0
    for t in range(a.n):
        nf = rng.randint(2, 4)
        alpha = rng.choice(["ab", "abc", "aé", "abé"])   # é is 2 UTF-8 bytes: exercises the byte cap
        files = ["".join(rng.choice(alpha) for _ in range(1 if rng.random() < 0.08 else rng.randint(2, a.maxlen))) for _ in range(nf)]
        L = rng.choice([None, None, 1, 2, 3])
        bf = brute_force_optimum(files, L)
        cfg = CONFIGS[t % len(CONFIGS)]
        proof = t < a.proofs
        with tempfile.TemporaryDirectory() as d:
            res = solve(files, L, cfg, Path(d), proof)
        ok = res.pop("_static_feasible") == (bf is not None)
        for name, r in res.items():
            if bf is None and name == "cgss" and r["status"] is None and r["crash"]:
                cgss_crash_infeasible += 1   # known CGSS bug on trivially infeasible hard clauses
                continue
            if bf is None:
                ok &= r["status"] == "UNSATISFIABLE"
            else:
                ok &= r["status"] == "OPTIMUM FOUND" and r["cost"] == bf and r["size"] == bf \
                    and r["replay"] is None
            if proof:
                want = "INF <= obj <= INF" if bf is None else f"{bf} <= obj <= {bf}"
                pv = r["veripb"] == [f"s VERIFIED BOUNDS {want}"]
                ok &= pv
                proofs_ok += pv
        infeasible += bf is None
        done += 1
        if not ok:
            fails += 1
            print("FAIL", json.dumps({"files": files, "L": L, "brute": bf, "cfg": cfg, "res": res}))
    print(json.dumps({"instances": done, "infeasible": infeasible, "failures": fails,
                      "proofs_checked_ok": proofs_ok, "proofs_requested": 2 * min(a.proofs, a.n),
                      "cgss_crash_on_infeasible": cgss_crash_infeasible}))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
