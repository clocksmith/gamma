"""Reconstruct headroom from only published teaching observations. No new policy fit."""

import json
from pathlib import Path
import sys

from bound import bounded, ranking, priority
from common import check, write, order, sha
from policy import read_rows, adopt, apply, expectation, features

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "readouts/evidence"


def audit():
    s = order()
    ids = s["lens"] + s["learn"]
    source = ORIGINAL / "teach"
    paths = [
        source / "local/local.jsonl",
        source / "peer/calls.jsonl",
        ORIGINAL / "model.json",
        ORIGINAL / "teach.json",
    ]
    local, peer = [read_rows(p, ids) for p in paths[:2]]
    model, truth = [json.loads(p.read_bytes()) for p in paths[2:]]
    w = model["ask"]["D"]
    timing = {"saved_ns": 0, "total_ns": 0, "baseline_ns": 0}
    rounds = []
    stats = {
        m: dict(correct=0, repairs=0, losses=0)
        for m in ("local", "calibrated", "A", "N", "F0", "FD", "peer")
    }
    for i in range(12):
        idx = [*range(8 * i, 8 * i + 8), *range(96 + 12 * i, 96 + 12 * i + 12)]
        rows = [local[j] for j in idx]
        first = {r["id"]: r["D"][0] for r in rows}
        ab = bounded(
            [dict(id=r["id"], gap=r["gap"], second=r["D"][1]) for r in rows], w, first.__getitem__
        )
        scores = {r["id"]: priority(r["gap"], *r["D"][:2], w) for r in rows}
        check(ab["ids"] == ranking(scores) and all(scores[k] <= ab["upper"][k] for k in scores), "rank")
        skipped = set(scores) - set(ab["order"])
        rounds.append(len(skipped))
        for r in rows:
            timing["saved_ns"] += r["ns"]["D"][0] if r["id"] in skipped else 0
            timing["total_ns"] += sum(r["ns"]["D"])
            timing["baseline_ns"] += r["ns"]["original"] + r["ns"]["render"]
        for method, metrics in stats.items():

            def rank(j):
                r = local[j]
                if method == "N":
                    return (int(r["gap"] > 0), abs(r["gap"]), r["id"])
                if method in ("FD", "F0"):
                    k = method[1]
                    return -apply(model["ask"][k], features(r, k)), r["id"]
                return abs(r["gap"]), r["id"]

            chosen = sorted(idx, key=rank)[:5]
            for j in idx:
                r, p = local[j], peer[j]
                y = truth[r["id"]] == "Yes"
                g = r["gap"]
                a = base = int(g > 0)
                if method == "peer":
                    a = p["vote"]
                elif method == "calibrated":
                    a = int(apply(model["cal"], [expectation(g)]) > 0)
                elif j in chosen and method != "local":
                    if method in ("A", "N"):
                        a = p["vote"]
                    else:
                        k = method[1]
                        item = dict(local=base, x={k: features(r, k)})
                        if adopt(model, item, p, k):
                            a = p["vote"]
                metrics["correct"] += int(a == y)
                metrics["repairs"] += int(a == y and base != y)
                metrics["losses"] += int(a != y and base == y)
    return dict(
        inputs={str(p.relative_to(ORIGINAL)): sha(p) for p in paths},
        first_skipped=rounds,
        observed=timing,
        counts=stats,
    )


if __name__ == "__main__":
    data = audit()
    if sys.argv[1:] == ["--save"]:
        write(HERE / "TEACHING.json", data)
    else:
        check(data == json.loads((HERE / "TEACHING.json").read_bytes()), "headroom")
    print(sum(data["first_skipped"]), data["observed"], data["counts"])
