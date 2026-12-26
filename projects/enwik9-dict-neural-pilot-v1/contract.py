"""Frozen tuning-only interface. No evaluation data leave the hash check."""
import hashlib
import json
import subprocess
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = {
    "PLAN.md": "7e430f235e5f1b03e9dfa9f831e204ba268b52f1f645ba72d3ed399ff87579cc",
    "experiment.json": "59b3630bf12778ae17af1d33678900fe63295a2aef6370e74bd5b3d1eee534df",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


for name, expected in FROZEN.items():
    require(digest((HERE / name).read_bytes()) == expected, name)
SPEC = json.loads((HERE / "experiment.json").read_bytes())
MODES = SPEC["dictionary"]["modes"]
C2 = SPEC["controls"]["C2"]
K = SPEC["dictionary"]["rankK1"]
DICTS = [(mode, v) for mode in MODES for v in SPEC["candidate"]["v"]]
NEURAL = [("C6", "byte", 256, g["l"], g["h"]) for g in SPEC["controls"]["C6"]["grid"]]
NEURAL += [("candidate", mode, g["v"], g["l"], g["h"])
           for mode in MODES for g in SPEC["candidate"]["grid"]]


def inputs(path):
    c = SPEC["corpus"]
    require(path.stat().st_size == c["bytes"], "wrong corpus size")
    data = path.read_bytes()
    parts = {}
    for name, s in c["splits"].items():
        block = data[s["start"]:s["end"]]
        require(digest(block) == s["sha256"], name)
        if name in ("train", "tune"):
            parts[name] = block
    return parts["train"], parts["tune"]


def learn(exe, data, mode, v):
    wire = subprocess.check_output([exe, str(v), mode], input=data)
    require(int.from_bytes(wire[:2], "little") == v, "size")
    words = [bytes([i]) for i in range(256)]
    i = 2
    while i < len(wire):
        n = wire[i]
        i += 1
        require(2 <= n <= 16 and i + n <= len(wire), "literal")
        words.append(wire[i:i+n])
        i += n
    require(len(words) == len(set(words)) == v, "vocabulary")
    return wire, words


def parse(data, words):
    trie = {}
    for idx, word in enumerate(words):
        node = trie
        for b in word:
            node = node.setdefault(b, {})
        node.setdefault(None, idx)
    ids = array("H")
    i = 0
    while i < len(data):
        node = trie[data[i]]
        best = node[None]
        j = i + 1
        while j < len(data) and data[j] in node:
            node = node[data[j]]
            best = node.get(None, best)
            j += 1
        ids.append(best)
        i += len(words[best])
    return ids


def asset(data):
    return {"bytes": len(data), "sha256": digest(data)}


def row(config, payload, assets, **details):
    regions = {key: asset(data) for key, data in assets.items()}
    size = sum(a["bytes"] for a in regions.values())
    require(size <= SPEC["limits"]["assetsBytes"], "assets exceed cap")
    return dict(config=config, payload=payload, assets=regions, assetBytes=size,
                framing=0, decoderSource=0, projected=7 * payload + size, **details)


def grid():
    configs = [("C1",), ("C3",)]
    configs += [("C2", c, d) for c in C2["chunkBytes"] for d in C2["maxdictBytes"]]
    configs += [(a, mode, v, k) for a in ("C4a", "C4b") for mode, v in DICTS for k in K]
    configs += [("C5", mode, v) for mode, v in DICTS]
    return configs + NEURAL


def decision(rows):
    require(sorted(tuple(r["config"]) for r in rows) == sorted(grid()), "incomplete grid")
    for r in rows:
        size = sum(a["bytes"] for a in r["assets"].values())
        require(0 <= size == r["assetBytes"] <= 131072 and r["payload"] > 0
                and r["framing"] == r["decoderSource"] == 0
                and r["projected"] == 7 * r["payload"] + size, "byte ledger")
    best = {}
    for r in sorted(rows, key=lambda r: (r["projected"], tuple(r["config"]))):
        best.setdefault(r["config"][0], r)
    control = min(r["projected"] for k, r in best.items() if k != "candidate")
    ceiling = 99 * control // 100
    gap = best["candidate"]["projected"] - ceiling
    return dict(selected={k: r["config"] for k, r in best.items()}, ceiling=ceiling,
                gap=gap, outcome="STOP" if gap > 0 else "REQUIRE_GATE_1")
