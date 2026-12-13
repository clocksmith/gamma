"""Paired item analysis. No strategy is selected by this comparison."""

import json, sys
from pathlib import Path
import re, datetime


def read(n):
    return json.load(open(n + ".json"))


def logs(n):
    return list(map(json.loads, open(n)))


cases = read("deadline")
w, a = read("summary"), read("alternatives")
dev = range(8, 24)
gold = [cases[i]["gold"] for i in dev]
base = [r for r in logs("d1.jsonl") if r["type"] == "decision"]


def answers(log, idx):
    rows = [r for r in log if r["type"] == "obs" and r["idx"] == idx and r["id"] in dev]
    assert [r["id"] for r in rows] == list(dev)
    return [r["answer"] for r in rows]


out = {"base": [base[i]["answer"] for i in dev]}
for k, idx in w["choices"].items():
    if idx >= 0:
        out[k] = answers(logs(w["observed"][str(idx)]), idx)
for k, idx in a["winners"].items():
    out[k] = answers(logs(a["selected"][k]["source"]), idx)
out["threshold"] = [
    "YES"
    if base[i]["scores"][0] - base[i]["scores"][1]
    > read("controls")["selected_threshold"]
    else "NO"
    for i in dev
]
out["compact"] = read("compact")["answers"][8:24]
out["calendar"] = []
for i in dev:
    d1, d2 = [
        datetime.date.fromisoformat(s)
        for s in re.findall(r"\d{4}-\d{2}-\d{2}", cases[i]["text"])
    ]
    weekdays = sum(
        (d1 + datetime.timedelta(days=k)).weekday() < 5
        for k in range(1, (d2 - d1).days + 1)
    )
    out["calendar"].append("YES" if weekdays > 2 else "NO")
assert out["calendar"] == gold


def diff(x, y):
    return dict(
        wins=[
            i + 8
            for i, (a, b, t) in enumerate(zip(out[x], out[y], gold))
            if a != b and a == t
        ],
        losses=[
            i + 8
            for i, (a, b, t) in enumerate(zip(out[x], out[y], gold))
            if a != b and b == t
        ],
    )


print(
    json.dumps(
        dict(
            answer_order=list(dev),
            answers=out,
            vs_threshold={k: diff(k, "threshold") for k in out},
            vs_base={k: diff(k, "base") for k in out},
        ),
        indent=2,
    )
)
