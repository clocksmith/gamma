"""Verify device input hashes and recompute activation and readout scores offline."""

import hashlib
import json
import sys
from pathlib import Path


def sha(name):
    return hashlib.sha256(Path(name).read_bytes()).hexdigest()


def lines(name):
    return [json.loads(l) for l in Path(name).read_text().splitlines()]


def verify(name, script, casefile, complete):
    log = lines(name)
    assert log[0]["type"] == "open" and log[0]["source"] == sha(script)
    assert (
        log[0]["pin"]
        == "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
    )
    if complete:
        assert log[-1]["type"] == "done" and log[0]["start"] == log[-1]["end"]
    if len(log) < 6:
        return
    assert log[4]["type"] == "projection" and log[4]["shape"] == [2304, 3072]
    assert (
        log[4]["before"]
        == "51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8"
    )
    if casefile:
        cases = json.load(open(casefile))
        answers = [e for e in log if e["type"] == "decision"]
        assert len(answers) == len(cases) if complete else len(answers) < len(cases)
        for row, c in zip(answers, cases):
            assert row["id"] == c["id"]
            assert row["answer"] == (
                "YES" if row["scores"][0] > row["scores"][1] else "NO"
            )
    for r in log:
        if r["type"] in ["obs", "decision"]:
            assert r["tokens"] <= 512 and r["ms"] > 0
        if r["type"] == "off":
            assert r["replay"]["scores"] == log[3]["warm"]["scores"]


for f in ["base", "conflict", "deadline", "run", "controls"]:
    for line in Path(f + ".sha256").read_text().splitlines():
        pin, name = line.split()
        if name == "run.mjs":
            name = f + ".mjs"
        if Path(name).is_file():
            assert sha(name) == pin, name
        else:
            assert name.startswith(("node_modules/", "server/", "chat-models."))
verify("b1.jsonl", "base.mjs", "cases.json", False)
verify("b2.jsonl", "base.mjs", "cases.json", True)
verify("c1.jsonl", "conflict.mjs", "conflict.json", True)
verify("d1.jsonl", "deadline.mjs", "deadline.json", True)
for f in sys.argv[1:]:
    verify(
        f,
        "run.mjs",
        None,
        lines(f)[-1]["type"] == "done",
    )
print("Device bindings and baseline records verified")
