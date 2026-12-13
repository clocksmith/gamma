"""All nine pre-existing fits, without test labels. See MENU.md."""

from fit import cases, X, edit, packet
import json
import numpy as np

support = json.load(open("support.json"))
plan = json.load(open("plans.json"))
trace = json.load(open("trace.json"))
y = np.array(
    [{"YES": 1, "NO": -1}[support[r["id"]]] if r["pair"] < 3 else np.nan for r in cases]
)
out = {}
for block in range(1, 13):
    now = [i for i, r in enumerate(cases) if r["block"] == block and r["pair"] < 3]
    old = [
        i
        for i, r in enumerate(cases)
        if r["block"] < block
        and r["pair"] < 3
        and r["policy"] == cases[now[0]]["policy"]
    ]
    test = [i for i, r in enumerate(cases) if r["block"] == block and r["pair"] > 2]
    b = str(block)
    out[b] = []
    for j in range(9):
        rows = (old if j > 4 else []) + now
        mask = edit(X[rows], y[rows], j)
        for a in ["fixed", "evolving"]:
            if j == trace[b][a]["j"]:
                assert packet(mask) == plan[b][a]
        margins = X[test] @ (1 - 2 * mask)
        out[b].append(
            dict(
                count=int(mask.sum()),
                margins=dict(zip([cases[t]["id"] for t in test], margins.tolist())),
            )
        )
print(json.dumps(out, indent=2))
