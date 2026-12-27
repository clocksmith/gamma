"""Reproduce the frozen class hashes, then measure the E3 grid once."""
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from bounded import Budget, files
from labels import ROOT, digest, inputs, require

RIVALS = {"xz": ["-9e", "-T1"], "zstd": ["-19", "-T1", "-q"], "bzip2": ["-9"]}
MODES = {"A1": 1, "A0": 0, "A2_16": 16, "A2_22": 22}
SOURCES = ["PLAN.md", "classes.json", "spec.sha256", "labels.py", "bounded.py", "adapt.py", "context.c"]
CLASS = ["prose_novel", "prose_repeat", "markup_novel", "markup_repeat"]


def sha(path):
    return digest(path.read_bytes())


def traces(path, size):
    raw = np.fromfile(path, "<u2")
    require(raw.size == size*8, "trace size")
    raw = raw[-8000000:].reshape(-1, 8)
    active = raw[:, 0] >= 32768
    require(np.all((raw >= 32768) == active[:, None]), "match flag")
    freq = raw & 32767
    require(freq.min() > 0 and freq.max() < 4096, "frequency")
    return (12.-np.log2(freq.astype(np.float64))).sum(1), active


def split(loss, labels, keys):
    return {key: dict(count=int((labels == i).sum()), bits=float(loss[labels == i].sum()))
            for i, key in enumerate(keys)}


def measure(budget, arm, kind, original):
    dest = budget.dest
    tag = arm + "_" + kind
    raw, stream, restored = dest/kind, dest/(tag+".bin"), dest/"restored"
    n = len(original)
    rec = dict(raw=n, rawSha256=digest(original))
    if arm in RIVALS:
        enc = [arm, *RIVALS[arm], "-c", raw]
        dec = [arm, "-dc", stream]
    else:
        snap = dest/"frozen" if arm == "A0" or tag == "A1_train" else "-"
        enc = [dest/"context", "e", str(MODES[arm]), str(n), dest/"enc.trace", snap]
        dec = [dest/"context", "d", str(MODES[arm]), str(n), dest/"dec.trace", snap]
        if tag == "A1_train":
            dec[-1] = dest/"frozen.decode"
    rec["encode"] = budget.run(tag+"-enc", enc, raw if arm in MODES else None, stream)
    rec["decode"] = budget.run(tag+"-dec", dec, stream if arm in MODES else None, restored)
    output = restored.read_bytes()
    require(output == original, "inverse "+tag)
    rec.update(roundtrip=digest(output), streamSha256=sha(stream), streamBytes=stream.stat().st_size)
    if kind == "combined":
        rec.update(trainSha256=digest(output[:2000000]), tuneSha256=digest(output[2000000:]))
    if arm in MODES:
        state = (dest/(tag+"-enc.log")).read_text().strip()
        require(state == (dest/(tag+"-dec.log")).read_text().strip() and len(state)==8, "state")
        rec.update(stateFNV32=state, traceSha256=sha(dest/"enc.trace"))
        require(rec["traceSha256"] == sha(dest/"dec.trace"), "probability replay")
        if tag == "A1_train":
            require(sha(dest/"frozen") == sha(dest/"frozen.decode"), "snapshot")
        if kind == "train":
            rec["prefixTrace"] = rec["traceSha256"]
        if kind == "combined":
            rec["prefixTrace"] = digest((dest/"enc.trace").read_bytes()[:32000000])
    return rec


def scores(rows):
    by = {(r["arm"], r["condition"]): r for r in rows}
    keys = {(a, c) for a in (*RIVALS, *MODES) for c in ("cold", "warm")
            if (a, c) != ("A0", "warm")}
    require(len(rows) == len(by) and set(by) == keys, "grid")
    bars = {}
    for c in ("cold", "warm"):
        bars[c] = min(by[a,c]["total"] for a in RIVALS)*99//100
    bars["cold"] = min(bars["cold"], 2106070)
    for r in rows:
        r["limit"] = (bars[r["condition"]]-r["fixed"])//7
        r["gap"] = r["total"]-bars[r["condition"]]
    selected = min(("A2_16", "A2_22"), key=lambda a: by[a,"cold"]["total"])
    both = ("cold", "warm")
    passed = {a: all(by[a,c]["gap"] <= 0 for c in both) for a in ("A1",selected)}
    p0 = by["A0","cold"]["payload"]
    p1 = by["A1","warm"]["payload"]
    supports = 100*p1 <= 95*p0 and any(passed.values())
    refutes = 100*p1 > 98*p0 and all(100*by[selected,c]["payload"] >
                                     99*by["A1",c]["payload"] for c in both)
    beats = all(100*by[selected,c]["total"] <= 99*by["A1",c]["total"] for c in both)
    choice = "b2" if supports and passed[selected] and (not passed["A1"] or beats) else (
        "b1" if supports and passed["A1"] else "no adaptive selection")
    return dict(bars=bars, selected=selected, passed=passed, supports=supports, refutes=refutes,
                cacheBeatsByOnePercent=beats, decision=choice)


def run(corpus, dest):
    dest.mkdir()
    budget = Budget(dest, previous=15)  # reserve for prior label reproduction and build checks
    sources = files(*SOURCES)
    require(sources["PLAN.md"] == "10cb4566d97fa5df4cdddef482eef3d410e86b183a8d4947192a341d19d2bbe3",
            "plan")
    for name in ("XZ_OPT", "XZ_DEFAULTS", "BZIP", "BZIP2", "ZSTD_CLEVEL", "ZSTD_NBTHREADS"):
        os.environ.pop(name, None)
    (dest/"before.json").write_text(json.dumps(sources))
    budget.run("labels", [sys.executable, ROOT/"labels.py", corpus, dest])
    budget.run("build", ["gcc","-std=c11","-Wall","-Wextra","-Werror","-pedantic","-O3",
                         ROOT/"context.c","-o",dest/"context"])
    train, tune = inputs(corpus)
    data = dict(train=train, combined=train+tune, tune=tune)
    for name, raw in data.items():
        (dest/name).write_bytes(raw)
    src = (ROOT/"context.c").read_bytes()
    cache = src.index(b"/* CACHE END */")+len(b"/* CACHE END */")-src.index(b"/* CACHE BEGIN */")
    rows, streams, baseline = [], {}, {}
    versions = {}
    for tool in (*RIVALS, "gcc"):
        v = subprocess.run([tool, "--version"], capture_output=True, check=True)
        versions[tool] = (v.stdout+v.stderr).decode().strip().splitlines()[0]
    for arm in (*RIVALS, *MODES):
        s = streams[arm] = {}
        for name in (["tune"] if arm == "A0" else data):
            rec = s[name] = measure(budget, arm, name, data[name])
            if name == "train":
                continue
            warm = name == "combined"
            cond = "warm" if warm else "cold"
            payload = rec["streamBytes"] - (s["train"]["streamBytes"] if warm
                                             else (128 if arm in MODES else 0))
            require(payload > 0, "nonpositive marginal payload")
            assets = (dest/"frozen").stat().st_size if arm == "A0" else 0
            source = len(src) if arm in MODES else 0
            fixed = assets+source+128
            row = dict(arm=arm, condition=cond, payload=payload, bpb=payload*8/1e6,
                       assets=assets, source=source, framing=128, fixed=fixed, total=7*payload+fixed)
            if arm in MODES:
                if warm:
                    require(s["train"]["prefixTrace"] == rec["prefixTrace"], "warm trace")
                loss, active = traces(dest/"enc.trace", len(data[name]))
                labels = np.fromfile(dest/cond, np.uint8)
                row.update(idealBits=float(loss.sum()), idealMinusActualBits=float(loss.sum()-8*payload),
                           firstSixBits=float(loss[:6].sum()), classes=split(loss, labels, CLASS))
                if arm == "A1":
                    baseline[cond] = loss
                if arm.startswith("A2"):
                    mask = (labels & 2) + active.astype(np.uint8)
                    keys = ["prose_off", "prose_on", "markup_off", "markup_on"]
                    row["match"] = split(loss, mask, keys)
                    row["gainOnMatch"] = split(baseline[cond]-loss, mask, keys)
            rows.append(row)
            print(arm, cond, payload, row["total"], "CPU", budget.spent(), flush=True)
    result = scores(rows)
    require(files(*SOURCES) == sources, "source drift")
    receipt = dict(sources=sources, versions=versions, cacheBlockBytes=cache, rows=rows,
                   binary=sha(dest/"context"), snapshot=sha(dest/"frozen"), streams=streams,
                   cpuCharged=budget.spent(), result=result)
    (dest/"e3.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
    print(result, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
