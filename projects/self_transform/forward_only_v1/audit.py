"""Offline reconstruction of all forward budgets, paired tests and stop decision."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from math import comb, isclose


def read(p):
    return json.loads(Path(p).read_bytes())


def main():
    streams = read("first/streams.json")
    previous = read("../lattice_subspace_v1/first/streams.json")
    score = read("first/result.json")
    clock = read("first/run.json")
    assert (
        hashlib.sha256(Path("base.q16").read_bytes()).hexdigest()
        == clock["base_sha256"]
        == read("../lattice_subspace_v1/first/gate2.json")["q_hash"]
    )
    assert (
        score["dictionary"] == 6 * (16 + 561 + 6 + 16)
        and score["dictionary"] * 5 < score["model"] == 18232
    )
    assert len(streams) == len(previous) == 24
    counts = Counter()
    arms = ["B1", "B2", "B3", "B4a", "C"]
    for i, (trial, old) in enumerate(zip(streams, previous)):
        assert trial["seed"] == old["seed"] == i and trial["angle"] == old["degrees"]
        assert len(trial["prefix"]) == 16 and len(trial["post"]) == 24
        assert trial["fork_before"] == trial["frozen_after"] != trial["live_after"]
        for j, row in enumerate(trial["prefix"] + trial["post"]):
            if j >= 16:
                assert (
                    row["person"] == old["episodes"][j - 16]["person"]
                    and row["number"] == j + 1
                    and row["same_base"]
                )
            for k in ["C"] if j < 16 else arms:
                v = row[k]
                assert v["calls"] == 16 and v["outer"] == (6 if k == "C" else 0)
                assert v["query_calls"] == 1 and v["undo"] == (
                    17 if k in ("B1", "B4a") else 16
                )
                assert 0 <= v["correct"] <= 24 and v["query"] >= 0
                counts.update(
                    {k if j >= 16 else "prefix": 1, "support": 16, "query": 1}
                )
    assert counts["support"] == score["support_calls"] == 52224
    assert counts["query"] == score["query_calls"] == score["episodes_checked"] == 3264
    allrows = [r for st in streams for r in st["post"]]
    probabilities = []
    for k in arms:
        summary = score["arms"][k]
        assert len(allrows) == counts[k] == summary["query_calls"] == 576
        assert summary["calls"] == 576 * 16
        assert sum(r[k]["correct"] for r in allrows) == summary["correct"]
        assert isclose(mean(r[k]["query"] for r in allrows), summary["loss"])
        if k == "C":
            continue
        diffs = [
            sum(r[k]["query"] - r["C"]["query"] for r in st["post"]) for st in streams
        ]
        wins = sum(d > 0 for d in diffs)
        assert wins == summary["C_wins"] and all(d != 0 for d in diffs)
        probabilities.append((sum(comb(24, j) for j in range(wins, 25)) / 2**24, k))
        assert isclose(
            1 - score["arms"]["C"]["loss"] / summary["loss"], summary["C_relative_gain"]
        )
    last = 0
    for i, (p, k) in enumerate(sorted(probabilities)):
        last = max(last, min(1, p * (4 - i)))
        assert last == score["arms"][k]["holm"]
    assert (
        not score["passed"] and score["arms"]["B2"]["loss"] < score["arms"]["C"]["loss"]
    )
    print(
        "Verified 24 stream schedules, matched budgets, 24 frozen forks, paired tests and stop."
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError()
    main()
