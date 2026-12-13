"""Label-dependent bounds. Never emits a selected program."""

import json
from collections import Counter
from statistics import median


def read(s):
    return json.load(open(s + ".json"))


data, trace, gold, external, score, reach = map(
    read, ["menu", "trace", "gold", "external", "score", "reach"]
)
answers = {
    (r["arm"], r["id"]): r["answer"] for r in map(json.loads, open("answers.jsonl"))
}
outside = {r["id"]: r for r in external}
rows = []
for b, menu in data.items():
    ids = list(menu[0]["margins"])
    choices = [
        {k: "YES" if v > 0 else "NO" for k, v in c["margins"].items()} for c in menu
    ]
    for arm in ["fixed", "evolving"]:
        assert all(choices[trace[b][arm]["j"]][k] == outside[k][arm] for k in ids)
    rows.append(
        dict(
            block=int(b),
            attainable_sets=len({tuple(c.values()) for c in choices}),
            ambiguous=sum(len({c[k] for c in choices}) > 1 for k in ids),
            block_max=max(sum(c[k] == gold[k] for k in ids) for c in choices),
            message_max=sum(any(c[k] == gold[k] for c in choices) for k in ids),
        )
    )
summary = {
    key: sum(x[key] for x in rows) for key in ("ambiguous", "block_max", "message_max")
}
summary["best_control"] = max(
    v["correct"] for a, v in score["arms"].items() if a != "evolving"
)
summary["unique_per_block"] = [x["attainable_sets"] for x in rows]
summary["min_abs_margin"] = min(
    abs(v) for m in data.values() for a in m for v in a["margins"].values()
)
for what, ids in [
    ("all", list(reach)),
    ("base_errors", [k for k in reach if answers["base", k] != gold[k]]),
]:
    if ids:
        dist = [reach[k] for k in ids]
        summary[what] = dict(
            min=min(dist),
            max=max(dist),
            median=median(dist),
            n=len(dist),
            within8=sum(v <= 8 for v in dist),
        )
print(json.dumps(dict(summary=summary, blocks=rows), indent=2))
