"""Recount the GPU actions and compare counterfactuals without using the optimizer."""

import base64, hashlib, json, statistics, struct
from collections import Counter
from pathlib import Path


def read(s):
    return json.loads(Path(s + ".json").read_text())


def events(s):
    return [json.loads(l) for l in Path(s + ".jsonl").read_text().splitlines()]


def timing(xs):
    return dict(
        n=len(xs),
        total=round(sum(xs), 3),
        median=round(statistics.median(xs), 3),
        maximum=round(max(xs), 3),
    )


plans, trace, score = map(read, ["plans", "trace", "score"])
checks = [e for e in events("check") if e["type"] == "check"]
ex = read("examples")
gold = read("gold")
d = {e["id"]: e for e in read("external")}
answers = {(a["arm"], a["id"]): a["answer"] for a in events("answers")}
base = [r for r in events("base") if r["type"] == "base" and "id" in r]
base_ids = {e["id"] for e in base}
assert len(base_ids) == 96
assert all(len(e["scores"]) == 2 for e in base)
root = next(r["root"] for r in events("base") if "root" in r)
for stage in ("base", "prompt", "check"):
    log = events(stage)
    assert log[-1]["end"] == log[0]["start"]
    assert next(e["replay"]["scores"] for e in log if e["type"] == "replay") == next(
        e["warm"]["scores"] for e in log if "warm" in e
    )
assert len(checks) == len({(r["block"], r["arm"]) for r in checks}) == 24
for r in checks:
    b, a = str(r["block"]), r["arm"]
    p = base64.b64decode(plans[b][a], validate=True)
    assert (
        len(p) == 332
        and p[:4] == b"EX06"
        and p[4:20].hex() == events("base")[0]["pin"][:32]
    )
    assert struct.unpack("<II", p[20:28]) == (146946, 145914)
    assert hashlib.sha256(p[:-16]).digest()[:16] == p[-16:]
    count = sum(x.bit_count() for x in p[28:-16])
    assert count == trace[b][a]["count"]
    assert r["revert"]["sha"] == root and (r["install"]["sha"] == root) == (count == 0)
    assert {x["id"] for x in r["results"]} == {
        e["id"] for e in ex if e["block"] == int(b) and e["pair"] > 2
    }
    for row in r["results"]:
        assert answers[a, row["id"]] == (
            "YES" if row["scores"][0] > row["scores"][1] else "NO"
        )
for b in ("1", "2", "3"):
    assert trace[b]["fixed"]["prior"] == trace[b]["evolving"]["prior"]
for b in plans:
    assert trace[b]["fixed"]["cv"] == trace[b]["evolving"]["cv"]
    if int(b) > 2:
        assert trace[b]["fixed"]["prior"] == trace["3"]["fixed"]["prior"]


def changed(a, c):
    return [
        e["id"]
        for e in ex
        if e["pair"] > 2 and answers[a, e["id"]] != answers[c, e["id"]]
    ]


summary = {}
for a, m in score["arms"].items():
    changes = changed(a, "base")
    fixed = [k for k in changes if answers[a, k] == gold[k]]
    summary[a] = dict(
        correct=m["correct"],
        after_fork=sum(m["correct_by_block"][2:]),
        corrections=fixed,
        regressions=[k for k in changes if k not in fixed],
    )
    if a in ["fixed", "evolving", "adapter", "online"]:
        summary[a]["fit_ms"] = timing([q[a]["ms"] for q in trace.values()])
    if a in ["base", "fixed", "evolving"]:
        summary[a]["external_disagreements"] = [
            k
            for k, v in d.items()
            if v["externalBase" if a == "base" else a] != answers[a, k]
        ]
    if a in ["base", "prompt", "fixed", "evolving"]:
        ev = (
            [e for e in events(a) if e["type"] == a and e.get("id") in d]
            if a in ["base", "prompt"]
            else [e for r in checks if r["arm"] == a for e in r["results"]]
        )
        assert len(ev) == 48
        summary[a].update(
            inference_ms=timing([e["ms"] for e in ev]),
            tokens=sum(e["tokens"] for e in ev),
        )
report = dict(
    arms=summary,
    root=root,
    blocks_with_different_programs=[
        b for b, o in plans.items() if o["fixed"] != o["evolving"]
    ],
    choices={a: [r[a]["j"] for r in trace.values()] for a in ["fixed", "evolving"]},
    nonidentity=sum(r["install"]["sha"] != root for r in checks),
    different_decisions=changed("fixed", "evolving"),
    by_action={
        kind: {
            stage: {
                metric: timing(
                    [
                        r[stage][metric]
                        for r in checks
                        if (r["install"]["sha"] != root) == active
                    ]
                )
                for metric in ("verifiedMs", "dispatchMs")
            }
            for stage in ("install", "revert")
        }
        for kind, active in [("exchange", True), ("identity", False)]
        if any((r["install"]["sha"] != root) == active for r in checks)
    },
    timings={
        k: timing([r[k]["verifiedMs"] for r in checks]) for k in ["install", "revert"]
    },
    support_ms=timing([r["ms"] for r in base if r["id"] not in d]),
    passes=all(
        t["gain"] >= 3 and t["holm_p"] < 0.025 for t in score["evolving_vs"].values()
    )
    and all(
        score["arms"]["evolving"]["correct_by_policy"][k] >= v
        for k, v in score["arms"]["base"]["correct_by_policy"].items()
    ),
)
print(json.dumps(report, indent=2))
