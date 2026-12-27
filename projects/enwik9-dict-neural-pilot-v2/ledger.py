"""Exact integer S0 arithmetic. This stage can only stop or request S1."""
import math
from mapping import SPEC, digest, require

NEURAL = {"C6": "byte", "C7": "flat", "mapped": "mapped"}
C2 = SPEC["controls"]["C2"]
KS = (128, 192, 224)
GRID = ([("C1",), ("C3",), ("C5",), ("C5T",)]
        + [("C2", c, d) for c in C2["chunkBytes"] for d in C2["maxdictBytes"]]
        + [(a, k) for a in ("C4a", "C4b") for k in KS] + [(a,) for a in NEURAL])
BUDGET = 70_000_000_000


def shape(arm, n):
    rows, d, v = SPEC["models"][NEURAL[arm]]
    require(n >= 3907, "train targets")
    h = (BUDGET//n - 16*v)//(d+16)
    per = (d+16)*h + 16*v
    require(h > 0 and 99*BUDGET <= 100*n*per <= 100*BUDGET, "MAC band")
    weights = rows*16 + (1280 if arm == "mapped" else 0) + per
    biases = h+16+v
    require(weights + biases*4 + 1030 <= 110592, "neural cap")
    return dict(hidden=h, parameters=weights+biases, weightBytes=weights, biasBytes=biases*4,
                forwardPerTarget=per, forwardPerPass=n*per, backwardPerPass=2*n*per,
                budgetPerPass=BUDGET, trainingMACs=12*n*per, calibrationMACs=n*per)


def region(data):
    return dict(bytes=len(data), sha256=digest(data))


def price(payload, size, history):
    if history:
        a, b, c = (history[k]["bytes"] for k in ("both", "left", "right"))
        require(a > b and c > 0, "invalid history")
        num, den = min(a-b, c), c
    else:
        num, den = 1, 1
    return dict(factor=[num, den], projected=7*payload+size+128,
                adjusted=7*((payload*num+den-1)//den)+size+128)


def row(config, payload, assets, history=None, **details):
    size = sum(map(len, assets.values()))
    require(size <= SPEC["limits"]["assetsBytes"], "asset cap")
    return dict(config=list(config), payload=payload, assetBytes=size,
                assets={k: region(v) for k, v in assets.items()}, framing=128,
                decoderSource=0, history=history, **price(payload, size, history), **details)


def validate(r):
    arm = r["config"][0]
    require(r["framing"] == 128 and r["decoderSource"] == 0, "S0 fixed cost")
    assets = r["assets"]
    size = sum(a["bytes"] for a in assets.values())
    require(0 <= size == r["assetBytes"] <= 131072 and r["payload"] > 0, "size")
    require(bool(r["history"]) == (arm in ("C1","C2","C3","C4a","C4b")), "history")
    require(all(r[k] == v for k, v in price(r["payload"], size, r["history"]).items()),
            "projection mismatch")
    if arm in NEURAL:
        stats = shape(arm, r["trainTargets"])
        require(stats == r["shape"] and r["updates"] == 15628, "schedule")
        require(r["payload"] == math.ceil(r["bits"]/8), "loss rounding")
        for k, n in (("weights", stats["weightBytes"]), ("biases", stats["biasBytes"]),
                     ("scales", 6), ("lut", 1024)):
            require(assets[k]["bytes"] == n, k)
    else:
        require(r["roundtrip"] == SPEC["corpus"]["splits"]["tune"]["sha256"], "decode")
        require(len(r["streamSha256"]) == 64, "stream hash")


def verdict(candidate, bar):
    return "MISS" if 100*candidate > 102*bar else "REQUIRE_S1"


def decision(rows):
    require(sorted(tuple(r["config"]) for r in rows) == sorted(GRID), "incomplete grid")
    by_arm = {}
    shared = {}
    for r in rows:
        validate(r)
        arm = r["config"][0]
        by_arm.setdefault(arm, []).append(r)
        expected = set()
        if arm in ("C4a", "C4b", "C5", "C5T", "C7", "mapped"):
            expected.add("B")
        if arm in ("C5T", "mapped"):
            expected.update(["S", "map"])
        if arm in ("C4a", "C4b"):
            expected.add("rank")
        if arm == "C2":
            expected.add("dictionary")
        if arm in ("C5", "C5T"):
            expected.add("cdf")
        if arm in NEURAL:
            expected.update(["weights", "biases", "scales", "lut"])
        require(set(r["assets"]) == expected, "missing or extraneous assets")
        for k in expected & {"S", "B", "map", "rank", "lut"}:
            a = r["assets"][k]
            require(shared.setdefault(k, a) == a, "inconsistent " + k)
    result = {}
    for metric in ("projected", "adjusted"):
        best = {a: min(group, key=lambda r: (r[metric], r["config"]))
                for a, group in by_arm.items()}
        rival = min((r for a, r in best.items() if a != "mapped"),
                    key=lambda r: (r[metric], r["config"]))
        bar = 99*rival[metric]//100
        cand = best["mapped"][metric]
        result[metric] = dict(selected={a:r["config"] for a,r in best.items()},
                              rival=rival["config"], ceiling=bar, gap=cand-bar,
                              conventional=min(r[metric] for a,r in best.items() if a not in NEURAL),
                              vsByte=cand-best["C6"][metric], vsFlat=cand-best["C7"][metric])
    bar = result["projected"]["ceiling"]
    candidate = by_arm["mapped"][0]["projected"]
    return dict(stage="S0", outcome=verdict(candidate, bar), candidate=candidate,
                bufferedCeiling=102*bar//100, **result)
