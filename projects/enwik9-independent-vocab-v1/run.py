"""Suby-only Stage 1. Review sources.sha256 before admitting the corpus."""

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np

from assets import clusters
from bounded import Budget, compile_all
from grid import (
    BASE,
    C,
    CLASSES,
    E3,
    FULL,
    MASK,
    PLAN,
    REGIONS,
    ROOT,
    TRAIN,
    TUNE,
    V2,
    VOCAB,
    digest,
    grid,
    header,
    pick_x,
    regions,
    require,
)

sys.path.insert(0, str(V2))
from mapping import inputs  # noqa: E402

FILES = (
    "PLAN.md",
    "assets.py",
    "bounded.py",
    "cluster.cpp",
    "grid.py",
    "learn.cpp",
    "run.py",
    "tc.c",
    "x.c",
    "test_stage.py",
    "audit.py",
)
NAMES = ("prose_novel", "prose_repeat", "markup_novel", "markup_repeat")


def sha(p):
    return digest(p.read_bytes())


def frozen():
    require(
        sha(ROOT / "PLAN.md") == PLAN
        and sha(BASE / "e3.json") == E3
        and sha(BASE / "classes.json") == CLASSES
        and sha(BASE / "labels.py")
        == "76690bd25d2a2b07c60d28f3545a0056ff8d26fd528603373cb0a8597e9bc187"
        and sha(V2 / "mapping.py")
        == "73d1787ca46239a269b52754ba00175110e1d694d6d9063e6ad252889521fc04",
        "baseline drift",
    )
    hashes = {f: sha(ROOT / f) for f in FILES}
    require(
        (ROOT / "sources.sha256").read_text() == "".join(f"{h}  {f}\n" for f, h in hashes.items()),
        "source drift",
    )
    return hashes


def build(b, train, tune):
    d = b.dest
    for key, raw in [("train", train), ("tune", tune), ("combined", train + tune)]:
        (d / key).write_bytes(raw)
    for key, limit in [("D1", 8192), ("D2", 8192), ("ref", 1024)]:
        print("building", key, b.spent(), flush=True)
        b.run(key, [d / "learn", key, str(limit)], d / "train", d / key, estimate=600)
    b.run("reference", [sys.executable, ROOT / "assets.py", d], estimate=600)
    log = json.loads((d / "builders.json").read_bytes())
    log["passes"] = {}
    for i, (broad, k) in enumerate(C, 1):
        if f"F{broad}" not in log["vocab"]:
            continue
        key = f"C{i}"
        n = VOCAB[broad][1]
        ids = d / f"F{broad}.train"
        require(sha(ids) == log["vocab"][f"F{broad}"]["train"]["sha256"], "cluster input")
        b.run(key, [d / "cluster", str(n), str(k)], ids, d / key, estimate=30)
        clusters((d / key).read_bytes(), n, k)
        log["passes"][key] = [
            dict(moves=int(m), F=float(f))
            for m, f in (line.split() for line in (d / (key + ".log")).read_text().splitlines())
        ]
    assets = {}
    for name in sorted({r for row in grid().values() for r in regions(row) if r}):
        p = d / name
        if not p.exists():
            continue
        b.run("xz-" + name, ["xz", "-9e", "-T1", "-c"], p, d / "info.xz", estimate=4)
        assets[name] = dict(raw=p.stat().st_size, sha256=sha(p), xz=(d / "info.xz").stat().st_size)
    return log, assets


def split(loss, mask, names):
    return {
        name: dict(count=int((mask == i).sum()), bits=float(loss[mask == i].sum()))
        for i, name in enumerate(names)
    }


def trace_stats(path, offset, classes):
    data = np.fromfile(path, "<u2", offset=2 * offset)
    freq = data & 32767
    require(freq.min() > 0 and freq.max() < 4096, "probability")
    loss = 12.0 - np.log2(freq.astype(np.float64))
    stats = dict(idealBits=float(loss.sum()), active=int((data >= 32768).sum()))
    if classes:
        active = (data >= 32768).reshape(-1, 8)
        require(np.all(active == active[:, :1]), "byte match")
        labels = np.fromfile(classes, np.uint8)
        loss = loss.reshape(-1, 8).sum(1)
        stats["classes"] = split(loss, labels, NAMES)
        stats["match"] = split(
            loss, (labels & 2) + active[:, 0], ("prose_off", "prose_on", "markup_off", "markup_on")
        )
    return stats


def stream(b, key, g, parts, kind, raw, ids, prefix=None):
    d = b.dest
    tag = key + "-" + kind
    x = key.startswith("X")
    split = 0 if kind == "tune" else 2000000
    nt = len(raw) if x else len(ids) // 2
    assets = header(key, g, len(raw), nt, split, parts)
    (d / "input").write_bytes(assets + raw)
    rec = dict(raw=len(raw), tokens=nt, headerSha256=digest(assets[:128]))
    for mode, src, dst in [("e", "input", "stream"), ("d", "stream", "decoded")]:
        args = [d / ("x" if x else "tc"), mode, d / (mode + ".trace")]
        if not x:
            args.append(d / "tokens")
        name = tag + "-" + mode
        rec[mode] = b.run(name, args, d / src, d / dst, estimate=60)
        state, coded, implicit = (d / (name + ".log")).read_text().split()
        trace = d / (mode + ".trace")
        require(trace.stat().st_size == int(coded) * 2, "decisions")
        if not x:
            require((d / "tokens").read_bytes() == ids, "tokenization " + name)
        rec[mode + "Replay"] = dict(
            state=state,
            coded=int(coded),
            implicit=int(implicit),
            trace=sha(trace),
            tokenSha256=None if x else sha(d / "tokens"),
        )
    wire = (d / "stream").read_bytes()
    output = (d / "decoded").read_bytes()
    require(
        wire.startswith(assets) and output == raw and rec["eReplay"] == rec["dReplay"], "inverse " + tag
    )
    rec.update(streamBytes=len(wire), streamSha256=digest(wire), roundtrip=digest(output))
    offset = 0
    if prefix:
        offset = prefix["eReplay"]["coded"]
        with (d / "e.trace").open("rb") as fp:
            rec["prefixTrace"] = digest(fp.read(2 * offset))
        rec.update(train=digest(output[:split]), tune=digest(output[split:]))
        require(
            rec["prefixTrace"] == prefix["eReplay"]["trace"]
            and rec["train"] == TRAIN
            and rec["tune"] == TUNE,
            "warm boundary",
        )
    if kind != "train":
        cond = "warm" if prefix else "cold"
        rec["stats"] = trace_stats(d / "e.trace", offset, d / cond if x else None)
    for name in ("e.trace", "d.trace"):
        (d / name).unlink()
    return rec


def arm(b, key, g, receipt, data):
    d = b.dest
    i, s, t, k, m = g[key]
    log = receipt["build"]
    if any(j is not None and f"F{j}" not in log["vocab"] for j in (i, s)):
        return {"status": "INFEASIBLE"}
    parts = []
    for r in regions(g[key]):
        part = (d / r).read_bytes() if r else b""
        if r:
            require(digest(part) == receipt["assets"][r]["sha256"], "asset " + r)
        parts.append(part)
    x = key.startswith("X")
    ids = {}
    for kind in ("train", "tune"):
        ids[kind] = b"" if x else (d / f"F{i}.{kind}").read_bytes()
        if not x:
            require(digest(ids[kind]) == log["vocab"][f"F{i}"][kind]["sha256"], "reference")
    ids["combined"] = ids["train"] + ids["tune"]
    streams = {}
    for kind in ("tune", "train", "combined"):
        streams[kind] = stream(b, key, g, parts, kind, data[kind], ids[kind], streams.get("train"))
    return dict(
        status="VALID", regions=dict(zip(REGIONS, regions(g[key]), strict=True)), streams=streams
    )


def run(corpus, dest, prior):
    require(platform.node().split(".")[0] == "suby" and platform.machine() == "x86_64", "Suby only")
    dest.mkdir()
    b = Budget(dest, prior)
    hashes = frozen()
    for key in ("XZ_OPT", "XZ_DEFAULTS"):
        os.environ.pop(key, None)
    versions = {
        exe: subprocess.check_output([exe, "--version"], text=True).splitlines()[0]
        for exe in ("gcc", "g++", "xz")
    }
    versions.update(python=platform.python_version(), numpy=np.__version__)
    compile_all(b)
    train, tune = inputs(corpus)
    require(digest(train) == TRAIN and digest(tune) == TUNE, "inputs")
    data = dict(train=train, tune=tune, combined=train + tune)
    b.run("labels", [sys.executable, BASE / "labels.py", corpus, dest], estimate=45)
    log, assets = build(b, train, tune)
    rec = dict(
        sources=hashes,
        build=log,
        assets=assets,
        host="suby",
        versions=versions,
        prior=prior,
        binaries={k: sha(dest / k) for k in ("tc", "x", "learn", "cluster")},
        raw={k: digest(v) for k, v in data.items()},
        # Only setup workers. Each stream carries its own two usage records.
        usage=[json.loads(line) for line in (dest / "usage.jsonl").read_text().splitlines()],
        arms={},
    )
    g = grid()
    order = ["F0", "F4", *(a for a in g if a not in ("F0", "F4"))]

    def add(key):
        print("arm", key, "CPU", b.spent(), flush=True)
        rec["arms"][key] = arm(b, key, g, rec, data)
        (dest / "partial.json").write_text(json.dumps(rec))

    for key in order:
        add(key)
    totals = {}
    for key in FULL:
        row = rec["arms"][key]
        if row["status"] == "VALID":
            r = sum(assets[a]["raw"] for a in row["regions"].values() if a)
            p = row["streams"]["tune"]["streamBytes"] - 128 - r
            totals[key] = (7 * p + 128 + r + (ROOT / "x.c").stat().st_size, r)
    selected = rec["selected"] = pick_x(totals)
    if selected:
        g = grid(selected)
        for key in MASK:
            add(key)
    require(frozen() == hashes, "drift")
    rec["cpu"] = b.spent()
    (dest / "receipt.json").write_text(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
    print("complete", selected, rec["cpu"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument(
        "--prior", type=float, required=True, help="CPU seconds previously used or reserved"
    )
    args = parser.parse_args()
    run(args.corpus, args.dest, args.prior)
