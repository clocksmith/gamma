"""Compare both CLIs on the public development set. No holdout or gate verdict."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
DEV = ROOT / "cases" / "dev"
KINDS = {"gamma.chemical_inference.case/v2": "ising",
         "gamma.chemical_inference.funnel-case/v1": "funnel",
         "gamma.chemical_inference.readout-case/v1": "readout"}


def compare(work):
    """Score existing results, retaining per-case problems without promoting a gate."""
    run = subprocess.run([sys.executable, "-B", "score/score.py", "--cases", DEV,
                          "--builder", work / "builder", "--oracle", work / "oracle",
                          "--out", work], cwd=ROOT, stdout=subprocess.PIPE, check=False)
    if run.returncode not in (0, 1):
        run.check_returncode()
    if not (work / "score.json").is_file():
        run.check_returncode()
        raise ValueError("The development scorer did not write its report")
    result = json.loads((work / "score.json").read_text())
    scores = result["cases"]
    inputs = sorted(DEV.glob("*.json"))
    if len(inputs) != 16 or set(scores) != {f.stem for f in inputs}:
        raise ValueError("Expected 16 public development cases with one result per case")
    for f in inputs:
        row = scores[f.stem]
        row["input_sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        if row["kind"] == "ising":
            a, b = (json.loads((work / seat / f.name).read_text())["exact_marginal"]
                    for seat in ("builder", "oracle"))
            row["max_marginal_difference"] = max(abs(x - y) for x, y in zip(a, b, strict=True))
    print(json.dumps({"scope": "public development only", "cases": scores,
                      "noise_screen": result["gates"]["G1_noise"]},
                     sort_keys=True, indent=2, allow_nan=False))
    return int(run.returncode != 0 or any(r["problems"] for r in scores.values()))


def main():
    with TemporaryDirectory() as directory:
        work = Path(directory)
        for seat, script in (("builder", "sim/run.py"), ("oracle", "checks/oracle.py")):
            (work / seat).mkdir()
            for f in sorted(DEV.glob("*.json")):
                kind = KINDS[json.loads(f.read_text())["schema"]]
                print(seat, f.stem, file=sys.stderr, flush=True)
                subprocess.run([sys.executable, "-B", script, kind, f, work / seat / f.name],
                               cwd=ROOT, stdout=sys.stderr, check=True)
        return compare(work)


if __name__ == "__main__":
    raise SystemExit(main())
