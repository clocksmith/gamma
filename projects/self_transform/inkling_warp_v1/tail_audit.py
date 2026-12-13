"""Recalculate local slopes, timing components and score changes from the raw log."""

import json, statistics, sys, math
from pathlib import Path


def audit(file):
    lines = Path(file).read_text().splitlines()
    assert lines[:3] == ["tail_probe.py: OK", "tail.sh: OK", "TAIL.md: OK"]
    rows = [json.loads(x) for x in lines[3:]]
    by = lambda tag: [r for r in rows if r["kind"] == tag]
    assert rows[-1]["kind"] == "done"
    ids = by("prefix")
    assert len(ids) == 4
    (warm,) = by("warmup")
    assert warm["vocab"] == 200058 and warm["rows"] == sum(
        len(x["target"]) for x in ids
    )
    controls = by("baseline")
    assert len(controls) == 3
    stats = {
        k: statistics.median(x["timing"][k] for x in controls)
        for k in ["tail", "head", "nll", "total"]
    }
    result = dict(
        positions=warm["rows"],
        prefix_seconds=sum(r["seconds"] for r in ids),
        medians=stats,
        base_nll=warm["loss"],
    )
    for name in ("anchor", "seed"):
        (diag,) = [x for x in by("jvp") if x["arm"] == name]
        assert math.isclose(diag["loss"], warm["loss"], abs_tol=1e-5)
        seq = [x for x in by("finite") if x["arm"] == name]
        sign = -1 if diag["slope"] > 0 else 1
        assert [r["step"] for r in seq] == [-0.001, 0.001] + [
            x * sign for x in [0.015625, 0.0625, 0.25, 1, 4]
        ]
        assert all(
            0 <= x["changed_routes"] <= x["positions"] == warm["rows"] + 12 for x in seq
        )
        best = min(seq[2:], key=lambda x: x["loss"])
        result[name] = dict(
            jvp_seconds=diag["timing"]["total"],
            slope=diag["slope"],
            central=(seq[1]["loss"] - seq[0]["loss"]) / 0.002,
            local_crossings=[x["changed_routes"] for x in seq[:2]],
            crossings=[x["changed_routes"] for x in seq[2:]],
            best_step=best["step"],
            best_nll=best["loss"],
        )
    return result


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), indent=1))
