"""Verify the six published intervention and lesson studies without loading a model."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STUDIES = (
    "readouts",
    "lesson_balance",
    "lesson_choice",
    "lesson_rewind",
    "lesson_toggle",
    "coda_skip",
)


def run(folder, *args):
    try:
        return subprocess.check_output([sys.executable, "-B", *args], cwd=folder)
    except subprocess.CalledProcessError as failure:
        if failure.output:
            sys.stderr.buffer.write(failure.output)
        raise


def same(actual, expected, name):
    if actual != expected:
        raise ValueError(f"Recorded evidence disagrees with replay in {name}")


def pins(folder, name):
    files = {}
    for row in (folder / name).read_text().splitlines():
        digest, rel = row.split("  ", 1)
        path = (folder / rel).resolve()
        if not path.is_relative_to(ROOT) or path in files:
            raise ValueError(f"Unexpected path {rel} in {name}")
        same(sha256(path.read_bytes()).hexdigest(), digest, rel)
        files[path] = digest
    if not files:
        raise ValueError(f"Empty manifest {name}")


def balance(folder):
    ratings = run(folder, "credit.py", "votes.zlib")
    same(ratings, (folder / "credit.json").read_bytes(), "lesson credit")
    a = json.loads(ratings)
    b = json.loads(run(folder, "-I", "independent.py", "votes.zlib"))
    same(a["digest"], b["uncompressed_sha256"], "packed predictions")
    same(
        a["jobs_vs_confirmations"],
        b["corrections_vs_matched_confirmations"],
        "job count",
    )
    same(set(a["jobs"]), set(b["jobs"]), "jobs")
    for key, scores in [
        ("totals", a["totals"]),
        *[(k, v["arms"]) for k, v in a["jobs"].items()],
    ]:
        ref = b["totals"] if key == "totals" else b["jobs"][key]
        same({k: v["correct"] for k, v in scores.items()}, ref["correct"], key)
        own = a if key == "totals" else a["jobs"][key]
        same(own["shapley"], ref["shapley"], key)


def verify(name):
    folder = ROOT / name
    print(f"Checking {name}", flush=True)
    if name == "lesson_balance":
        pins(folder, "INPUTS.sha256")
    for file in ("FREEZE.sha256", "RESULT.sha256"):
        pins(folder, file)
    run(folder, "-m", "unittest", "discover")
    if name == "lesson_balance":
        balance(folder)
    elif name == "readouts":
        run(folder, "check_other_host.py")
    elif name == "lesson_rewind":
        run(folder, "audit.py")
    elif name == "coda_skip":
        run(folder, "portable.py")
    else:
        run(folder, "verify.py")
    if name in ("lesson_rewind", "lesson_toggle"):
        run(folder, ROOT / "lesson_rewind/timings.py")
    elif name == "readouts":
        run(folder / "live", "-m", "unittest", "discover")
    elif name == "lesson_choice":
        run(folder, "differences.py")
        for stage in ("teaching", "evaluation"):
            run(folder, "costs.py", stage)
    elif name == "coda_skip":
        run(folder, "-I", "check_bounds.py")


if __name__ == "__main__":
    for study in STUDIES:
        verify(study)
    print(f"Verified {len(STUDIES)} studies from recorded observations.")
