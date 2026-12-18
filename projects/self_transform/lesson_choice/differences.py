"""Post-score comparison of the frozen actions. Keep the changed request IDs available."""

import json
import sys

from assess import HERE, ORIGINAL, panels
from context import get
from lessons import routes
from common import check, write
from policy import apply, expectation


def count(phase):
    root = HERE / "evidence"
    folder = root / phase
    name = "teach" if phase == "teaching" else "test"
    labels = get(ORIGINAL / (name + ".json"))
    calibrated = get(ORIGINAL / "model.json")["cal"]
    votes = ORIGINAL / name / "peer/calls.jsonl"
    peer = {r["id"]: r["vote"] for r in map(json.loads, votes.read_text().splitlines())}
    support, requests, probes, local = panels(root, phase)
    policies = get(folder / "policy.json")
    original = get(folder / "report.json")["overall"]
    verified = {}
    for q in requests:
        rid = q["id"]
        job = rid[:3]
        g = local[rid]["gap"]
        choices = routes(support[job], q, phase == "evaluation", policies[job])
        outputs = dict(
            plain=g > 0, calibrated=apply(calibrated, [expectation(g)]) > 0, Qwen=bool(peer[rid])
        )
        outputs.update({m: probes[rid, ids]["gap"] > 0 for m, ids in choices.items()})
        for m, v in outputs.items():
            verified.setdefault(m, set())
            if v == (labels[rid] == "Yes"):
                verified[m].add(rid)
    check({m: len(v) for m, v in verified.items()} == original["totals"], "method totals")
    comparisons = {}
    for m, chosen in verified.items():
        comparisons[m] = {}
        for ref, other in verified.items():
            if ref == m:
                continue
            gains, losses = chosen - other, other - chosen
            if m in original["contrasts"]:
                r = original["contrasts"][m][ref]
                check((len(gains), len(losses)) == (r["gains"], r["losses"]), "count disagreement")
            jobs = {
                j: sum(r.startswith(j) for r in gains) - sum(r.startswith(j) for r in losses)
                for j in support
            }
            net = len(gains) - len(losses)
            comparisons[m][ref] = dict(
                repaired=sorted(gains),
                spoiled=sorted(losses),
                net=net,
                without_one=[net - max(jobs.values()), net - min(jobs.values())],
            )
    return comparisons


if __name__ == "__main__":
    output = HERE / "evidence/changes.json"
    comparisons = {p: count(p) for p in ("teaching", "evaluation")}
    if sys.argv[1:] == ["--save"]:
        write(output, comparisons)
    else:
        check(get(output) == comparisons, "changes")
    for k, d in comparisons["evaluation"].items():
        if k != "plain":
            print(k, len(d["plain"]["repaired"]), len(d["plain"]["spoiled"]), d["plain"]["without_one"])
