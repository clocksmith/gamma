"""Rejection tests on corrupted copies in memory and a temporary directory."""

import json, subprocess, sys, tempfile
from pathlib import Path

script = Path("report.py").resolve()


def check(change):
    log = [json.loads(x) for x in Path("e1.jsonl").read_text().splitlines()]
    change(log)
    with tempfile.TemporaryDirectory() as tmp:
        corrupted = Path(tmp) / "corrupted.jsonl"
        corrupted.write_text("".join(json.dumps(x) + "\n" for x in log))
        r = subprocess.run(
            [sys.executable, str(script), "deadline.json", "d1.jsonl", str(corrupted)],
            capture_output=True,
        )
        assert r.returncode and "AssertionError" in r.stderr.decode()


def first(log, kind):
    return next(r for r in log if r["type"] == kind)


check(lambda r: first(r, "off")["undo"].update(state="corrupt"))
check(lambda r: first(r, "on")["apply"].update(state="corrupt"))
check(lambda r: first(r, "obs").update(answer="invalid"))
check(lambda r: first(r, "packet").update(relative=0.7))
check(lambda r: r.pop(r.index(first(r, "obs"))))
print("Five corrupted variants rejected")
