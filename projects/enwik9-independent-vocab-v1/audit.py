"""Stdlib-only recomputation of all Stage 1 projections and selection tests."""

import argparse
import json
import math
from pathlib import Path
import re

from grid import (
    BASE,
    B1024,
    C,
    CLASSES,
    CONDITIONS,
    E3,
    FULL,
    H,
    MASK,
    PLAN,
    REGIONS,
    ROOT,
    S320,
    TRAIN,
    TUNE,
    VOCAB,
    digest,
    grid,
    header,
    pick_x,
    regions,
    require,
)


def sha(text):
    return re.fullmatch("[0-9a-f]{64}", text)


def baseline():
    raw = (BASE / "e3.json").read_bytes()
    require(digest(raw) == E3 and digest((BASE / "classes.json").read_bytes()) == CLASSES, "E3")
    e3 = json.loads(raw)
    rivals = {}
    for row in e3["rows"]:
        a, c = row["arm"], row["condition"]
        if a in ("xz", "zstd", "bzip2", "A1", "A2_22"):
            require(row["total"] == 7 * row["payload"] + 128 + row["source"], "rival")
            rivals.setdefault(a, {})[c] = dict(payload=row["payload"], total=row["total"])
    base = {c: rivals["A2_22"][c]["total"] for c in CONDITIONS}
    require(base == dict(cold=1901125, warm=1760299), "baseline")
    return rivals, base, e3["streams"]["A2_22"]["combined"]["rawSha256"]


def builders(rec):
    log = rec["build"]
    reached = log["reached"]
    require(
        log["S320"] == S320
        and log["B1024"] == B1024
        and reached["0"] == 256
        and reached["1"] >= 1024
        and all(256 <= v <= 8192 for v in reached.values())
        and log["referenceSize"] == min(1024, reached["2"])
        and sha(log["reference"]),
        "builders",
    )
    ok = {i for i, (d, n) in enumerate(VOCAB) if reached[str(d)] >= n}
    require(set(log["vocab"]) == {f"F{i}" for i in ok}, "vocab grid")
    lengths = {f"size{i}": 2 for i in range(4)}
    for i in ok:
        d, n = VOCAB[i]
        if i:
            lengths[f"F{i}"] = 2 + 4 * (n - 256) if d != 3 else None
        for kind, size in [("train", 2000000), ("tune", 1000000)]:
            v = log["vocab"][f"F{i}"][kind]
            require(sha(v["sha256"]) and size <= v["tokens"] * 16 <= 16 * size, "tokens")
    for j, (i, k) in enumerate(H, 1):
        if i not in ok:
            continue
        name = f"H{j}"
        count = VOCAB[i][1]
        internal = (count - 1 + (1 << k) - 2) // ((1 << k) - 1)
        lengths[name] = internal + 2 * (count + internal - 1)
        require(sum(log["depth"][name].values()) == count, "H depths")
    for j, (i, k) in enumerate(C, 1):
        if i not in ok:
            continue
        name = f"C{j}"
        lengths[name] = VOCAB[i][1] * k // 8
        passes = log["passes"][name]
        require(
            1 <= len(passes) <= 6
            and (len(passes) == 6 or not passes[-1]["moves"])
            and all(p["moves"] > 0 for p in passes[:-1])
            and all(0 <= p["moves"] <= VOCAB[i][1] and math.isfinite(p["F"]) for p in passes),
            "M4 passes",
        )
    require(set(rec["assets"]) == set(lengths), "regions")
    for name, size in lengths.items():
        a = rec["assets"][name]
        require(
            sha(a["sha256"])
            and a["xz"] > 0
            and (
                a["raw"] == size
                if size
                else 2 + 3 * (VOCAB[int(name[1:])][1] - 256)
                <= a["raw"]
                <= 2 + 17 * (VOCAB[int(name[1:])][1] - 256)
            ),
            "region " + name,
        )
    require(rec["assets"]["F1"]["sha256"] == S320, "D1 prefix")
    return ok


def condition(key, cond, streams, parts, base, source):
    warm = cond == "warm"
    end = streams["combined" if warm else "tune"]
    start = streams["train"] if warm else None
    r = sum(a["raw"] for a in parts.values())
    p = end["streamBytes"] - (start["streamBytes"] if warm else 128 + r)
    fixed = 128 + r + source
    total = 7 * p + fixed
    stats = end["stats"]

    def diff(k):
        return end["eReplay"][k] - (start["eReplay"][k] if warm else 0)

    nt = end["tokens"] - (start["tokens"] if warm else 0)
    require(
        p > 0
        and nt > 0
        and diff("implicit") >= 0
        and 0 <= stats["active"] <= diff("coded")
        and 0 < stats["idealBits"] <= 12 * diff("coded"),
        "counts",
    )
    if key.startswith("X"):
        require(nt == 1000000 and diff("coded") == 8000000 and not diff("implicit"), "byte X")
        classes = json.loads((BASE / "classes.json").read_text())[cond]
        for k in ("match", "classes"):
            table = stats[k]
            require(
                sum(a["count"] for a in table.values()) == 1000000
                and math.isclose(sum(a["bits"] for a in table.values()), stats["idealBits"]),
                "splits",
            )
        require(
            all(v["count"] == classes[k] for k, v in stats["classes"].items())
            and 8 * sum(v["count"] for k, v in stats["match"].items() if k.endswith("_on"))
            == stats["active"],
            "class and match flags",
        )
    return dict(
        payload=p,
        bpb=p * 8 / 1e6,
        total=total,
        relative=total / base,
        maxPayload=(base * 99 // 100 - fixed) // 7,
        source=source,
        assets=r,
        framing=128,
        tokensPerByte=nt / 1e6,
        codedPerByte=diff("coded") / 1e6,
        implicitPerByte=diff("implicit") / 1e6,
        idealMinusActualBits=stats["idealBits"] - 8 * p,
        **stats,
    )


def checked(key, g, rec, base, usage):
    x = key.startswith("X")
    row = rec["arms"][key]
    names = regions(g[key])
    require(
        row["status"] == "VALID" and row["regions"] == dict(zip(REGIONS, names, strict=True)),
        "regions " + key,
    )
    parts = {k: rec["assets"][v] for k, v in row["regions"].items() if v}
    lengths = [bytes(rec["assets"][n]["raw"]) if n else b"" for n in names]
    streams = row["streams"]
    for name, n in [("train", 2000000), ("tune", 1000000), ("combined", 3000000)]:
        s = streams[name]
        a = s["eReplay"]
        nt = n
        if not x:
            ref = rec["build"]["vocab"][f"F{g[key][0]}"]
            nt = sum(v["tokens"] for v in ref.values()) if name == "combined" else ref[name]["tokens"]
            require(
                sha(a["tokenSha256"])
                and (name == "combined" or a["tokenSha256"] == ref[name]["sha256"]),
                "token trace",
            )
        head = header(key, g, n, nt, 0 if name == "tune" else 2000000, lengths)[:128]
        require(
            s["tokens"] == nt
            and s["raw"] == n
            and s["roundtrip"] == rec["raw"][name]
            and digest(head) == s["headerSha256"]
            and a == s["dReplay"]
            and sha(a["trace"])
            and re.fullmatch("[0-9a-f]{8}", a["state"])
            and sha(s["streamSha256"])
            and s["streamBytes"] >= 136 + sum(map(len, lengths)),
            "replay " + key,
        )
        for mode in ("e", "d"):
            require(s[mode]["tag"] == key + "-" + name + "-" + mode, "usage tag")
            usage.append(s[mode])
    end = streams["combined"]
    require(
        end["prefixTrace"] == streams["train"]["eReplay"]["trace"]
        and end["train"] == TRAIN
        and end["tune"] == TUNE,
        "prefix",
    )
    src = (ROOT / ("x.c" if x else "tc.c")).stat().st_size
    return {c: condition(key, c, streams, parts, base[c], src) for c in CONDITIONS}


def decide(rows, base, selected):
    g = grid(selected)
    tests = {}
    independent, nested, single = [], [], []

    def t(key, c):
        return rows[key][c]["total"]

    def passes(key, comp):
        if any(k not in rows for k in comp):
            return None
        return all(100 * t(key, c) <= 99 * min([base[c]] + [t(k, c) for k in comp]) for c in CONDITIONS)

    for key in g:
        if key not in rows:
            tests[key] = {"status": "INFEASIBLE"}
            continue
        b, s, tree, _, _ = g[key]
        info = tests[key] = {"G": passes(key, [])}
        comp = None
        if key[0] in "NLHC":
            comp = [f"F{b}"] + ([f"F{s}"] if s is not None else [])
        if tree:
            for c in CONDITIONS:
                p, q = t(key, c), t(f"F{b}", c)
                if key == "R2" and "R1" in rows:
                    rows[key][c]["toFlatT1"] = p / t("R1", c)
                rows[key][c].update(
                    toFlat=p / q,
                    band="value" if 100 * p <= 98 * q else "weak" if 100 * p <= 99 * q else "none",
                )
        if key == selected:
            comp = ["Xa", "Xd", "Xe"]
        if key == "Xb":
            comp = ["Xa", "Xe"]
        if key == "Xc":
            comp = ["Xa", "Xd"]
        if comp:
            info.update(controls=comp, twoSpace=passes(key, comp))
            if info["twoSpace"]:
                (nested if key.startswith("N") else independent).append(key)
        if (key.startswith("F") and key != "F0") or key == "Xa":
            info["single"] = passes(key, [] if key == "Xa" else ["F0"])
            if info["single"]:
                single.append(key)

    def rank(key):
        r = rows[key]["cold"]
        return r["total"], r["assets"] + r["source"], list(g).index(key)

    if independent:
        result, best = "Y-ind", min(independent, key=rank)
    elif nested:
        result, best = "Y-nest", min(nested, key=rank)
    elif single:
        result, best = "T", min(single, key=lambda a: (t(a, "cold"), list(g).index(a)))
    else:
        result, best = "N", "A2_22"
    return dict(decision=result, winner=best, tests=tests, coderEffect=tests["F0"]["G"])


def audit(rec):
    rivals, base, both = baseline()
    require(
        rec["raw"] == dict(train=TRAIN, tune=TUNE, combined=both) and rec["host"] == "suby", "scope"
    )
    pins = {
        name: h
        for h, name in (line.split() for line in (ROOT / "sources.sha256").read_text().splitlines())
    }
    require(
        rec["sources"] == pins
        and pins["PLAN.md"] == PLAN
        and all(digest((ROOT / name).read_bytes()) == h for name, h in pins.items()),
        "source drift",
    )
    ok = builders(rec)
    selected = rec["selected"]
    g = grid(selected)
    require(set(g) == set(rec["arms"]), "INCOMPLETE grid")
    usage = list(rec["usage"])
    rows = {}
    for key, (b, s, *_) in g.items():
        if any(i not in ok for i in (b, s) if i is not None):
            require(rec["arms"][key] == {"status": "INFEASIBLE"}, "propagation")
        else:
            rows[key] = checked(key, g, rec, base, usage)
    require(
        selected
        == pick_x({a: (r["cold"]["total"], r["cold"]["assets"]) for a, r in rows.items() if a in FULL}),
        "X selection",
    )
    require(
        0 <= rec["prior"] <= rec["cpu"] <= 5400
        and len({w["tag"] for w in usage}) == len(usage)
        and sum(w["cpu"] for w in usage) + rec["prior"] <= rec["cpu"] + 0.1
        and all(
            w["exit"] == 0
            and 0 <= w["cpu"]
            and 0 < w["wall"] <= 600
            and 0 < w["peakRSS"] <= 2**31
            and w["cumulativeCPU"] <= rec["cpu"]
            for w in usage
        ),
        "resources",
    )
    return dict(
        selected=selected,
        rivals=rivals,
        bars={c: base[c] * 99 // 100 for c in CONDITIONS},
        rows=rows,
        **decide(rows, base, selected),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipt", type=Path, nargs="?", default=ROOT / "receipt.json")
    p.add_argument("--write", type=Path, help="create a new derived ledger")
    args = p.parse_args()
    result = audit(json.loads(args.receipt.read_bytes()))
    if args.write:
        with args.write.open("x") as fp:
            print(json.dumps(result, indent=2, sort_keys=True), file=fp)
    else:
        require(result == json.loads((ROOT / "scores.json").read_bytes()), "scores")
    print(result["decision"], result["winner"], result["selected"], len(result["rows"]), "valid")
