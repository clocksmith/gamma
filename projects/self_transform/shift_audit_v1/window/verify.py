"""Recreate the independent transfer verdict and the extra fused comparison."""

import json
from pathlib import Path
from statistics import median
import sys

from ref.judge import score


def verify(path):
    rows = json.loads((path / "results.json").read_text())
    extra = json.loads((path / "extra.json").read_text())
    verdict = score(rows)
    assert verdict == json.loads((path / "verdict.json").read_text())
    d = verdict["domains"]["bike"]
    fused = {row["name"]: row["fused_ns"] for row in extra}
    assert len(fused) == len(extra) == 12
    ratios = []
    for case in d["cases"]:
        times = fused[case["name"]]
        assert len(times) == 7 and all(type(x) is int and x > 0 for x in times)
        ratios.append(median(times) / case["total"]["median_ns"]["dual"])
    for k in d["arms"].values():
        assert k["correct"] == k["valid_bound"] == 12
    print("Rolling window gate", verdict["pass"], "fused ratio", median(ratios))


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
