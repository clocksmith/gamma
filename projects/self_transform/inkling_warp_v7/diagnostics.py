import base64
import json
import re
import sys

import numpy as np

data = json.load(open("deadline.json"))
base = [x for x in map(json.loads, open("d1.jsonl")) if x["type"] == "decision"]
target = np.array([1 if x["gold"] == "YES" else -1 for x in data])


def scores(rows):
    return np.array([x["scores"][0] - x["scores"][1] for x in rows])


m = scores(base)


def metrics(v):
    correct = (v > 0) == (target[: len(v)] > 0)

    def pairs(start, end):
        hits = correct[start:end].reshape(-1, 2)
        diff = v[start:end] * target[start:end]
        return dict(
            correct=int(hits.sum()),
            complete=int(hits.all(1).sum()),
            oriented=int((diff.reshape(-1, 2).sum(1) > 0).sum()),
        )

    return dict(
        fit=pairs(0, 8),
        dev=pairs(8, 24),
        retained=int(correct[24:].sum()) if len(v) == 28 else None,
        corrected=[
            i for i in range(8, 24) if correct[i] and (m[i] > 0) != (target[i] > 0)
        ],
        lost=[
            i for i in range(8, 24) if not correct[i] and (m[i] > 0) == (target[i] > 0)
        ],
    )


def simple(field):
    h = np.stack(
        [np.frombuffer(base64.b64decode(x[field]), dtype="<f4") for x in base]
    ).astype(float)
    contrast = (h[:8] * target[:8, None]).reshape(4, 2, -1).sum(1)
    d = (contrast / np.linalg.norm(contrast, axis=1)[:, None]).mean(0)
    return (h - h[:8].mean(0)) @ d


def quality(t):
    hits = (m[:8] > t) == (target[:8] > 0)
    return hits.reshape(-1, 2).all(1).sum(), hits.sum(), -abs(t)


q = np.sort(m[:8])
t = max([0, q[0] - 1, q[-1] + 1, *((q[1:] + q[:-1]) / 2)], key=quality)
calendar = []
for case in data[:24]:
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", case["text"])
    d1, d2 = np.array(dates, dtype="datetime64[D]")
    calendar.append(1 if np.busday_count(d1 + 1, d2 + 1) > 2 else -1)
assert np.array_equal(calendar, target[:24])
out = {
    "base": metrics(m),
    "threshold": metrics(m - t),
    "selected_threshold": float(t),
    "hidden": metrics(simple("h")),
    "gated": metrics(simple("key")),
    "calendar": metrics(np.array(calendar)),
}
if len(sys.argv) > 1:
    report = json.load(open(sys.argv[1]))
    for name, idx in report["choices"].items():
        if idx < 0:
            continue
        obs = [
            r
            for r in map(json.loads, open(report["observed"][str(idx)]))
            if r["type"] == "obs" and r["idx"] == idx
        ]
        v = scores(obs)
        out[name] = metrics(v)
        out[name]["delta_mean"] = float(np.mean((v - m)[8:24]))
        out[name]["delta_sd"] = float(np.std((v - m)[8:24]))
print(json.dumps(out, indent=2))
