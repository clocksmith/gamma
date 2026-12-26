"""Check a tuning report against the source and wire layout without training."""
import json
import math
from pathlib import Path
import re
import sys

from contract import FROZEN, HERE, NEURAL, SPEC, decision, digest, require


def sha(value):
    require(re.fullmatch("[0-9a-f]{64}", value), "missing SHA-256")


def audit(report):
    rows = report["rows"]
    require(report["decision"] == decision(rows), "selection")
    expected = [("neural", i) for i in range(len(NEURAL))] + [("classical", 0)]
    runs = report["runs"]
    require([(r["kind"], r["index"]) for r in runs] == expected, "workers")
    for run in runs:
        require(run["frozen"] == FROZEN and run["corpus"] == SPEC["corpus"]["splits"],
                "inputs")
        require(run["device"] == "cpu" and run["threads"] == 2
                and 0 < run["seconds"] <= 600 and 0 < run["peakRssUpperBytes"] <= 2**31,
                "resource caps")
        files = ("contract.py", "learn.cpp", "screen.py", run["kind"] + ".py")
        require(run["sources"] == {f: digest((HERE / f).read_bytes()) for f in files},
                "implementation drift")
        sha(run["builder"])
        for key in ("builder", "arch", "system", "python"):
            require(run[key] == runs[0][key], "worker drift")
    vocabularies = {}
    ranks = {}
    for r in rows:
        config = r["config"]
        arm = config[0]
        assets = r["assets"]
        sizes = {}
        for a in assets.values():
            sha(a["sha256"])
        if arm in ("C4a", "C4b", "C5", "candidate"):
            mode, v = config[1:3]
            key = mode, v
            vocab = assets["vocab"]
            require(vocabularies.setdefault(key, vocab) == vocab, "vocabulary drift")
            sizes["vocab"] = vocab["bytes"]
            require(3*(v-256)+2 <= sizes["vocab"] <= 17*(v-256)+2, "vocabulary size")
            if arm.startswith("C4"):
                sizes["rank"] = 2*v
                require(ranks.setdefault(key, assets["rank"]) == assets["rank"], "rank drift")
            if arm == "C5":
                sizes["cdf"] = 2*v
        if arm == "C2":
            sizes["dictionary"] = assets["dictionary"]["bytes"]
            require(0 < sizes["dictionary"] <= config[2]
                    and r["samples"] == math.ceil(2000000/config[1]), "zstd training")
        if arm in ("C6", "candidate"):
            v, length, hidden = config[2:]
            sizes.update(weights=32*(v + length*hidden + hidden),
                         biases=4*(hidden+32+v), scales=5, lut=1024)
            require(r["updates"] == 15628 and r["payload"] == math.ceil(r["bits"]/8),
                    "neural projection")
            sha(r["floatParametersSha256"])
            for field, n in (("trainTargets", 2000000), ("tuneTargets", 1000000)):
                require(n//16 <= r[field] <= n and (v != 256 or r[field] == n), field)
        else:
            sha(r["streamSha256"])
            require(r["roundtripSha256"] == SPEC["corpus"]["splits"]["tune"]["sha256"],
                    "roundtrip")
            for tool in ("xz", "zstd"):
                require(SPEC["arch"][tool] in r["tools"][tool], "tool drift")
        require({k: a["bytes"] for k, a in assets.items()} == sizes, config)
    return report["decision"]


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "screen.json"
    print(json.dumps(audit(json.loads(path.read_text())), indent=2))
