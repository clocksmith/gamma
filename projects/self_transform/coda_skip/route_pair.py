"""Separate the local selection lock, adoption lock and delayed grading step."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from panel import JOBS, lines, order, read
from common import check, compact, write
from compare import compare, schedule
from policy import adopt, apply, checked_peer, expectation, features

HERE = Path(__file__).resolve().parent
POLICY = HERE / "used.json"
ORIGINAL = HERE.parent / "readouts/evidence"
ARMS = ("A", "N", "F0", "FC", "FD")
RIVALS = ("local", "calibrated", "canonical", "canonical_A", "A", "N", "F0", "FC")


def subset():
    m = read(ORIGINAL / "model.json")
    return dict(
        cal=m["cal"], **{stage: {k: m[stage][k] for k in ("0", "C", "D")} for stage in ("ask", "take")}
    )


def batches(folder, model):
    data = lines(folder / "local/batches.jsonl")
    check(len(data) == 48, "batch count")
    for i, ids in enumerate(order()):
        pair = data[2 * i : 2 * i + 2]
        check(all(t["index"] == i for t in pair), "index")
        records = [t["result"] for t in pair]
        check(tuple(t["path"] for t in records) == schedule(i), "path rotation")
        a, b = compare(*records, model["ask"]["D"])
        check([r["id"] for r in a["rows"]] == ids, "request sequence")
        yield a, b


def select(full, small, model):
    group = []
    for row in full["rows"]:
        rid, g = row["id"], row["gap"]
        group.append(
            dict(
                id=rid,
                local=int(g > 0),
                gap=g,
                C=row["C"],
                D=[full["first"][rid], row["second"], g],
                selected={},
            )
        )
    for arm in ARMS:

        def key(r):
            if arm == "N":
                return r["local"], abs(r["gap"]), r["id"]
            if arm == "A":
                return abs(r["gap"]), r["id"]
            k = arm[1]
            return -apply(model["ask"][k], features(r, k)), r["id"]

        picked = [r["id"] for r in sorted(group, key=key)[:5]]
        if arm == "FD":
            check(picked == small["ranking"]["ids"], "selection disagrees with shorter path")
        for row in group:
            row["selected"][arm] = int(row["id"] in picked)
    return group


def choices(folder, model):
    return [r for full, small in batches(folder, model) for r in select(full, small, model)]


def decide(rows, model, lookup):
    decisions = []
    for row in rows:
        accepted = {}
        for m, yes in row["selected"].items():
            if not yes:
                continue
            reply = lookup(row["id"])
            check(reply["id"] == row["id"], "wrong peer response")
            checked_peer(reply)
            if m in ("A", "N"):
                accepted[m] = 1
            else:
                k = m[1]
                plan = dict(local=row["local"], x={k: features(row, k)})
                accepted[m] = adopt(model, plan, reply, k)
        decisions.append(dict(**row, accept=accepted))
    return decisions


def replies(folder, model):
    rows = read(folder / "choices.json")
    check(rows == choices(folder, model), "changed selection")
    raw = lines(folder / "peer/calls.jsonl")
    check([p["id"] for p in raw] == [r["id"] for r in rows], "peer coverage")
    by_id = {p["id"]: p for p in raw}
    result = decide(rows, model, by_id.__getitem__)
    # Reconstruct the alternative gate using only actual first reads of the shorter path.
    votes = {r["id"]: r["accept"]["FD"] for r in result if r["selected"]["FD"]}
    for _, small in batches(folder, model):
        for r in small["rows"]:
            rid = r["id"]
            if rid not in small["ranking"]["ids"]:
                continue
            local = dict(gap=r["gap"], D=[small["first"][rid], r["second"], r["gap"]])
            action = adopt(
                model, dict(local=int(r["gap"] > 0), x={"D": features(local, "D")}), by_id[rid], "D"
            )
            check(votes[rid] == action, "shortcut adoption")
    for p in raw:
        checked_peer(p)
    return [dict(**r, peer=p["vote"], peer_yes=p["yes"]) for r, p in zip(result, raw, strict=True)]


def tally(rows, labels, model):
    expected_ids = [r for batch in order() for r in batch]
    check([r["id"] for r in rows] == expected_ids, "coverage")
    check(set(labels) == {r[:-1] for r in expected_ids} and set(labels.values()) == {"Yes", "No"}, "key")
    truth = {rid: int((labels[rid[:-1]] == "Yes") == rid.endswith("+")) for rid in expected_ids}
    answers = {}
    for row in rows:
        local = row["local"]
        answers[row["id"]] = dict(
            local=local,
            peer=row["peer"],
            calibrated=int(apply(model["cal"], [expectation(row["gap"])]) > 0),
            **{m: row["peer"] if row["accept"].get(m) else local for m in ARMS},
        )
    for rid, outputs in answers.items():
        direct = answers[rid[:-1] + "+"]
        for new, base in [("canonical", "local"), ("canonical_A", "A")]:
            outputs[new] = direct[base] ^ int(rid.endswith("-"))

    def delta(m, ref):
        effects = {k: int(v[m] == truth[k]) - int(v[ref] == truth[k]) for k, v in answers.items()}
        by_job = {j: sum(e for k, e in effects.items() if k.startswith(j)) for j in JOBS}
        total = sum(effects.values())
        return dict(
            repairs=list(effects.values()).count(1),
            losses=list(effects.values()).count(-1),
            net=total,
            by_job=by_job,
            without_one=[total - max(by_job.values()), total - min(by_job.values())],
        )

    def summary(m):
        wins = {k: v[m] == truth[k] for k, v in answers.items()}
        paired = [(wins[k + "+"], wins[k + "-"]) for k in labels]
        diff = delta(m, "local")
        return dict(
            positive=sum(a for a, b in paired),
            negative=sum(b for a, b in paired),
            correct=sum(wins.values()),
            both=sum(a and b for a, b in paired),
            consistent=sum(a == b for a, b in paired),
            repairs=diff["repairs"],
            losses=diff["losses"],
        )

    by_method = {m: summary(m) for m in answers[rows[0]["id"]]}
    changes = {m: delta("FD", m) for m in by_method if m != "FD"}
    coverage = {}
    for m in ARMS:
        cases = [row for row in rows if row["selected"][m]]
        check(len(cases) == 120, "budget")
        sides = {}
        for mode in ("+", "-", "both"):
            group = [r for r in cases if mode == "both" or r["id"].endswith(mode)]
            raw = [int(r["peer"] == truth[r["id"]]) - int(r["local"] == truth[r["id"]]) for r in group]
            kept = [x * r["accept"][m] for r, x in zip(group, raw, strict=True)]
            sides[mode] = dict(
                calls=len(group),
                accepted=sum(r["accept"][m] for r in group),
                on_no=sum(not r["local"] for r in group),
                errors=sum(r["local"] != truth[r["id"]] for r in group),
                fixes=raw.count(1),
                risks=raw.count(-1),
                repairs=kept.count(1),
                losses=kept.count(-1),
            )
        stats = sides["both"]
        check(all(stats[k] == by_method[m][k] for k in ("repairs", "losses")), "interventions")
        coverage[m] = sides
    requirements = {m: changes[m]["net"] >= 8 and changes[m]["without_one"][0] > 0 for m in RIVALS}
    requirements["both_directions"] = all(
        by_method["FD"][k] > by_method["A"][k] for k in ("positive", "negative")
    )
    return dict(
        scores=by_method,
        comparisons=changes,
        referrals=coverage,
        requirements=requirements,
        quality=all(requirements.values()),
    )


def grade(folder, model):
    rows = lines(folder / "decisions.jsonl")
    check(rows == replies(folder, model), "changed decisions")
    labels = folder / "author/labels.json"
    result = tally(rows, read(labels), model)
    second = subprocess.check_output(
        [sys.executable, "-I", "-B", HERE / "independent.py", labels, POLICY, folder / "decisions.jsonl"]
    )
    check(result["scores"] == json.loads(second), "independent scorer")
    return result


def main(folder, stage):
    model = subset()
    if stage == "model":
        write(POLICY, model)
        return
    check(model == read(POLICY), "model changed")
    if stage == "choose":
        check(not (folder / "peer").exists() and not (folder / "author").exists(), "isolate calls")
        data = choices(folder, model)
        write(folder / "choices.json", data)
        print("selected", Counter(k for r in data for k, v in r["selected"].items() if v))
    elif stage == "decide":
        check(not (folder / "author").exists(), "isolate key")
        data = replies(folder, model)
        with (folder / "decisions.jsonl").open("x") as f:
            f.writelines(map(compact, data))
        print("accepted", Counter(k for r in data for k, v in r["accept"].items() if v))
    elif stage == "grade":
        data = grade(folder, model)
        write(folder / "report.json", data)
        print(data["scores"], "quality", data["quality"])
    else:
        raise ValueError("stage")


if __name__ == "__main__":
    main(HERE / "evidence", sys.argv[1])
