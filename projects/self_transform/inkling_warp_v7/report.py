"""Development scoring. No confirmation labels or fitted solver required."""

import json, math, statistics, base64, hashlib, sys
from pathlib import Path
from collections import Counter

data = json.load(open(sys.argv[1]))


def lines(path):
    return list(map(json.loads, Path(path).read_text().splitlines()))


base = lines(sys.argv[2])
assert base[-1]["type"] == "done"
root = next(r["before"] for r in base if r["type"] == "projection")
pred = {-1: [r for r in base if r["type"] == "decision"]}
fit, dev, ret = [
    [r["id"] for r in data if r["part"] == key] for key in ("fit", "dev", "retain")
]
assert len(fit) == 8 and len(dev) == 16 and len(ret) == 4


def correct(x, i):
    return pred[x][i]["answer"] == data[i]["gold"]


assert len({data[i]["pair"] for i in dev if not correct(-1, i)}) >= 6
observed = {}
packets = None
proofs = {}
for file in sys.argv[3:]:
    log = lines(file)
    assert log[0]["pin"] == base[0]["pin"]
    assert next(r["before"] for r in log if r["type"] == "projection") == root
    a = [r for r in log if r["type"] == "packet"]
    assert len(a) == 8
    assert packets is None or [r["packet"] for r in a] == [r["packet"] for r in packets]
    packets = a
    for v in [r for r in log if r["type"] == "off"]:
        idx = v["idx"]
        assert idx not in observed
        observed[idx] = file
        q = a[idx]
        packet = base64.b64decode(q["packet"])
        assert (
            len(packet) == 304
            and packet[:4] == b"DL08"
            and packet[4:20].hex() == base[0]["pin"][:32]
        )
        assert packet[-16:] == hashlib.sha256(packet[:-16]).digest()[:16]
        assert packet[22] == q["f"] and abs(q["relative"] - 0.5) <= 0.005
        on = next(r["apply"] for r in log if r["type"] == "on" and r["idx"] == idx)
        assert on["state"] == q["expected"] != root
        assert v["undo"]["state"] == root
        assert v["replay"]["scores"] == next(
            r["warm"]["scores"] for r in log if "warm" in r
        )
        pred[idx] = [r for r in log if r["type"] == "obs" and r["idx"] == idx]
        proofs[idx] = dict(
            install_ms=on["verifiedMs"],
            undo_ms=v["undo"]["verifiedMs"],
            changed=q["count"],
            moved=q["relative"],
            preparation_ms=q["prepMs"],
        )
assert sorted(observed) == list(range(8))


def stat(x):
    assert [r["id"] for r in pred[x]] == list(range(len(data)))
    for row in pred[x]:
        assert row["answer"] == ("YES" if row["scores"][0] > row["scores"][1] else "NO")

    def nll(i):
        a, b = pred[x][i]["scores"]
        return math.log1p(math.exp((b - a) * (1 if data[i]["gold"] == "YES" else -1)))

    return dict(
        fit_loss=statistics.mean(nll(i) for i in fit),
        fit=sum(correct(x, i) for i in fit),
        dev=sum(correct(x, i) for i in dev),
        pairs=sum(
            all(correct(x, i) for i in dev if data[i]["pair"] == p)
            for p in range(5, 13)
        ),
        retain=sum(correct(x, i) for i in ret),
        fixed=[i for i in dev if correct(x, i) and not correct(-1, i)],
        lost=[i for i in dev if not correct(x, i) and correct(-1, i)],
        retained_lost=[i for i in ret if correct(-1, i) and not correct(x, i)],
        max_margin_change=max(
            abs(
                (pred[x][i]["scores"][0] - pred[x][i]["scores"][1])
                - (pred[-1][i]["scores"][0] - pred[-1][i]["scores"][1])
            )
            for i in dev
        ),
        **proofs.get(x, {}),
    )


stats = {x: stat(x) for x in pred}
choices = {"base": -1}
for f, n in enumerate(["linear", "nonlinear", "rotation", "translation"]):
    choices[n] = min(
        [i for i, p in enumerate(packets) if p["f"] == f],
        key=lambda i: stats[i]["fit_loss"],
    )
a = choices["nonlinear"]
b = choices["linear"]
decisions = [i for i in dev if pred[a][i]["answer"] != pred[b][i]["answer"]]
pairs = sorted({data[i]["pair"] for i in decisions})
passed = (
    len(pairs) >= 6
    and not stats[a]["retained_lost"]
    and all(stats[a]["dev"] >= stats[x]["dev"] + 2 for x in choices.values() if x != a)
)
print(
    json.dumps(
        dict(
            base_sha=root,
            observed=observed,
            choices=choices,
            results={k: stats[v] for k, v in choices.items()},
            disagreements=decisions,
            discordant_pairs=pairs,
            passes=passed,
            all=stats,
        ),
        indent=2,
    )
)
