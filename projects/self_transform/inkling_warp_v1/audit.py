"""Offline check for both supervised reference tasks. No model, network or GPU."""

import hashlib
import json
from pathlib import Path
import sys
from statistics import median

TASKS = ["strict-range-string", "tensor-byte-range"]
ARMS = ["base", "lora", "spectral", "rotation", "plane"]
FAMILIES = ["spectral", "rotation", "plane"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ok(row, text):
    if row["suite"] == "retention":
        return text.strip() == row["expected"]
    try:
        return json.loads(text.strip()) == row["expected"]
    except ValueError:
        return False


def audit(root):
    assert __debug__
    log = [json.loads(l) for l in (root / "answers.jsonl").read_text().splitlines()]
    target = json.loads((root / "targets.json").read_text())
    assert list(target) == TASKS
    seen = {}
    packets = {}
    buffers = {}
    prompt = None
    active = None
    for r in log:
        if r["type"] == "open":
            assert r["source"] in {
                sha(Path(x).read_bytes())
                for x in (
                    "generate.mjs",
                    "before-reset.mjs",
                    "projected.mjs",
                    "table.mjs",
                )
            }
            active = None
            probe = None
        elif r["type"] == "probe":
            probe = r["text"]
            if prompt is None:
                prompt = probe
            assert probe == prompt
        elif r["type"] == "upload":
            assert r["count"] == 120
            active = r["label"]
            assert len(r["actual"]) == 120
            assert buffers.setdefault(active, r["actual"]) == r["actual"]
            assert packets.setdefault(active, r["sha"]) == r["sha"]
        elif r["type"] == "answer":
            key = (r["task"], r["arm"], r["id"])
            assert key not in seen and r["ms"] > 0 and r["promptTokens"] > 0
            assert probe is not None
            assert active == (
                r["task"] + "-" + r["arm"] if r["arm"] in FAMILIES else None
            )
            seen[key] = r
        elif r["type"] == "done":
            assert r is log[-1] and active is None and r["reset"]["text"] == prompt
        else:
            assert (
                r["type"] == "loaded"
                and r["vendor"] == "amd"
                and r["dtypes"] == ["f16"]
            )
    assert log[-1]["type"] == "done" and len(seen) == 320 and len(packets) == 7
    for r in log:
        if r["type"] == "upload":
            assert set(r["actual"]) == set(buffers[None])
            assert sorted(r["changed"]) == sorted(
                name
                for name, digest in r["actual"].items()
                if buffers[None][name] != digest
            )
    rebuilt = [json.loads(l) for l in (root / "rebuilt.jsonl").read_text().splitlines()]
    assert {(x["task"], x["family"]) for x in rebuilt} == {
        (t, f) for t in TASKS for f in FAMILIES
    }
    assert len(rebuilt) == 6 and all(
        set(r["hashes"]) == set(buffers[None]) for r in rebuilt
    )
    projection = json.loads((root / "projection.json").read_text())
    result = {}
    for task in TASKS:
        codes = json.loads((root / "decoded.json").read_text())[task]
        labels = target[task]
        assert len(labels) == len({p["id"] for p in labels}) == 32
        assert [p["suite"] for p in labels] == ["task"] * 24 + ["retention"] * 8
        for f in FAMILIES + ["seed", "plane-v2"]:
            b = (root / (task + "-" + f + ".packet")).read_bytes()
            assert len(b) == (32 if f == "seed" else 512)
            assert hashlib.sha256(b[:-16]).digest()[:16] == b[-16:]
            if f == "seed":
                assert int.from_bytes(b[4:8], "little") == codes["seed"]
                n = int.from_bytes(b[8:12], "little")
                assert [(((n >> (3 * i)) & 7) - 3) * 0.04 for i in range(10)] == codes[
                    "factors"
                ]
        x = [z for z in projection["rows"] if z["task"] == task]
        assert (
            len(x) == len({z["tensor"] for z in x}) == 120
            and min(z["slope"] for z in x) > 0
        )
        for f, z in projection["summary"][task].items():
            n, dot, err = map(sum, zip(*(r["stats"][f] for r in x)))
            energy = sum(r["energy"] for r in x)
            assert (2 * dot - n) / energy == z["improvement"]
        result[task] = {}
        for arm in ARMS:
            rows = [seen[task, arm, p["id"]] for p in labels]
            assert all(r["suite"] == p["suite"] for p, r in zip(labels, rows))
            passed = [ok(p, r["text"]) for p, r in zip(labels, rows)]
            if arm == "base":
                baseline = passed
                texts = [r["text"] for r in rows]
            delta = dict(
                task=sum(passed[:24]),
                retained=sum(passed[24:]),
                fixed=[i for i in range(24) if passed[i] and not baseline[i]],
                broken=[i for i in range(24) if baseline[i] and not passed[i]],
                retention_lost=[
                    i for i in range(24, 32) if baseline[i] and not passed[i]
                ],
                changed_text=[i for i, r in enumerate(rows) if texts[i] != r["text"]],
                median_task_ms=median(r["ms"] for r in rows[:24]),
            )
            if arm in ("base", "lora"):
                delta["historical_text_parity"] = sum(
                    r["text"] == p[arm] for r, p in zip(rows, labels)
                )
            result[task][arm] = delta
    return result


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=1))
