"""Reconstruct the decision from complete strings and checked packet replays."""

import hashlib, json, sys, re, zlib
from pathlib import Path
from audit import ok, TASKS, sha


def decompose(text, goal):
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    bare = (
        isinstance(value, str)
        and re.fullmatch(r"bytes=[0-9]+-[0-9]+", value) is not None
    )
    found = re.findall(r"(?<![a-zA-Z0-9])bytes=([0-9]+)-([0-9]+)(?![0-9])", text)
    exact_range = len(found) == 1 and "bytes=" + "-".join(found[0]) == goal
    return bare, exact_range, re.findall(r"[0-9]+", text) == re.findall(r"[0-9]+", goal)


def score(root):
    assert __debug__
    targets = json.loads((root / "targets.json").read_text())
    runs = [json.loads(r) for r in (root / "walks.jsonl").read_text().splitlines()]
    reference = [
        json.loads(r) for r in (root / "answers.jsonl").read_text().splitlines()
    ]
    assert runs[-1]["type"] == "done"
    assert runs[-1]["off"]["text"] == reference[-1]["reset"]["text"]
    saved = [r for r in runs if r["type"] == "sites"]
    assert len(saved) > 0 and all(
        r["layers"] == [22, 23]
        and r["baseline"] == saved[0]["baseline"]
        and r["snapshotBytes"] == 28311552
        for r in saved
    )
    assert all(
        r["source"] == Path("WALK.sha256").read_text().split()[0]
        for r in runs
        if r["type"] == "open"
    )
    assert len([r for r in runs if r["type"] == "answer"]) == 64
    out = {}
    for task in TASKS:
        (choice,) = [r for r in runs if r.get("task") == task and r["type"] == "choice"]
        b = bytes.fromhex(choice["packet"])
        assert len(b) <= 512 and hashlib.sha256(b[:-16]).digest()[:16] == b[-16:]
        assert b[:4] == b"IT01" and b[5:8] == bytes([22, 23, 4])
        assert (
            b[8:24].hex()
            == json.loads((root / "verified.json").read_text())["sha"][:32]
        )
        system, items = json.loads(zlib.decompress(b[24:-16], -15))
        assert len(items) == 4
        raw = (root / task / "train.jsonl").read_bytes()
        assert (
            sha(raw) + "  " + task + "/train.jsonl"
            in Path("TRAJECTORY.sha256").read_text().splitlines()
        )
        for pair, line in zip(items, raw.splitlines()):
            assert [system, *pair] == [
                x["content"] for x in json.loads(line)["messages"]
            ]
        grid = choice["gridRows"]
        assert [r["s"] for r in grid] == [0, 0.25, -0.25, 1, -1, 4, -4]
        assert all(len(r["losses"]) == 4 for r in grid)
        idx = min(range(len(grid)), key=lambda i: sum(grid[i]["losses"]))
        assert choice["idx"] == b[4] == idx
        assert grid[0]["hashes"] == saved[0]["baseline"]
        rebuild = [r for r in runs if r.get("task") == task and r["type"] == "rebuild"]
        assert rebuild and all(r["actual"] == grid[idx]["hashes"] for r in rebuild)
        assert any(
            r["type"] == "restored"
            and r["task"] == task
            and r["baseline"] == saved[0]["baseline"]
            for r in runs
        )
        table = {}
        for arm in ["base", "lora", "plane", "spectral", "rotation", "trajectory"]:
            rows = [
                x for x in reference + runs if x.get("arm") == arm and x["task"] == task
            ]
            assert len(rows) == 32
            assert [x["id"] for x in rows] == [x["id"] for x in targets[task]]
            correct = [ok(p, x["text"]) for p, x in zip(targets[task], rows)]
            if arm == "base":
                base = correct
            syntax, ranges, endpoints = zip(
                *(
                    decompose(x["text"], p["expected"])
                    for x, p in zip(rows[:24], targets[task])
                )
            )
            table[arm] = dict(
                exact=sum(correct[:24]),
                bare=sum(syntax),
                range_literal=sum(ranges),
                numeric_pair=sum(endpoints),
                fixes=[i for i in range(24) if correct[i] and not base[i]],
                breaks=[i for i in range(24) if not correct[i] and base[i]],
                retained=sum(correct[24:]),
                retention_lost=[i for i in range(24, 32) if base[i] and not correct[i]],
            )
        arm = table["trajectory"]
        out[task] = dict(
            packet_bytes=len(b),
            step=grid[idx]["s"],
            losses=[sum(x["losses"]) / 4 for x in grid],
            arms=table,
            clears_screen=arm["exact"] >= 10 and not arm["retention_lost"],
        )
    out["pass_both"] = all(x["clears_screen"] for x in out.values())
    return out


if __name__ == "__main__":
    print(json.dumps(score(Path(sys.argv[1])), indent=1))
