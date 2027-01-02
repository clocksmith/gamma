#!/usr/bin/env python3
"""Compare WWX builds on the same inputs and modes. Python 3.9+, a C11 compiler.

Run from the collection folder after `python3 assemble.py`:
    python3 two-layer/bench.py --out result.json INPUT [INPUT ...]
Every archive is decoded by the build that made it and compared with the input.
Sizes are deterministic. Times and memory depend on the host and on --jobs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
FLAGS = ["-O3", "-std=c11"]
MODES = {"auto": [], "raw": ["--raw"], "wrt": ["--wrt"]}
WRT_CAPABLE = {"gemini", "codex", "two-layer", "hybrid"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def timed(cmd):
    start = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, status, usage = os.wait4(proc.pid, 0)
    seconds = time.perf_counter() - start
    err = proc.stderr.read().decode(errors="replace")
    proc.stderr.close()
    rss = usage.ru_maxrss * (1 if platform.system() == "Darwin" else 1024)
    return os.waitstatus_to_exitcode(status), seconds, rss, err


def one(job):
    impl, binary, src, mode, tmp = job
    base = Path(tmp) / f"{impl}-{mode}-{src.name}"
    arc, back = base.with_suffix(".wwb"), base.with_suffix(".out")
    rc, enc, enc_rss, err = timed([str(binary), "c", *MODES[mode], str(src), str(arc)])
    row = {"impl": impl, "input": src.name, "mode": mode}
    if rc:
        row["error"] = f"encode exit {rc}: {err.strip()[-200:]}"
        return row
    rc, dec, dec_rss, err = timed([str(binary), "d", str(arc), str(back)])
    exact = rc == 0 and sha256(back) == sha256(src)
    row.update(bytes=arc.stat().st_size, archive_sha256=sha256(arc), exact=exact,
               encode_s=round(enc, 2), decode_s=round(dec, 2),
               encode_peak_mib=round(enc_rss / 2**20), decode_peak_mib=round(dec_rss / 2**20))
    arc.unlink()
    if back.exists():
        back.unlink()
    print(json.dumps(row), flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", type=Path)
    ap.add_argument("--impls", default="gemini,codex,xml-depth,two-layer")
    ap.add_argument("--modes", default="auto,raw")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    impls, modes = a.impls.split(","), a.modes.split(",")
    with tempfile.TemporaryDirectory(dir=a.out.resolve().parent) as tmp:
        builds = {}
        for impl in impls:
            src = ROOT / "build" / impl / "wwx_beat.c"
            builds[impl] = {"source_bytes": src.stat().st_size,
                            "source_gzip9_bytes": len(gzip.compress(src.read_bytes(), 9, mtime=0)),
                            "source_sha256": sha256(src)}
            binary = Path(tmp) / impl
            subprocess.run(["cc", *FLAGS, str(src), "-lm", "-o", str(binary)], check=True)
            builds[impl]["binary_bytes"] = binary.stat().st_size
        inputs = {p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)} for p in a.inputs}
        jobs = [(i, Path(tmp) / i, p.resolve(), m, tmp) for p in a.inputs for i in impls for m in modes
                if m != "wrt" or i in WRT_CAPABLE]
        jobs.sort(key=lambda j: -j[2].stat().st_size)
        with ThreadPoolExecutor(a.jobs) as pool:
            rows = list(pool.map(one, jobs))
    for row in rows:
        if "bytes" in row:
            row["complete_bytes"] = row["bytes"] + builds[row["impl"]]["source_gzip9_bytes"]
    cc = subprocess.run(["cc", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    a.out.write_text(json.dumps({
        "host": platform.node().split(".")[0], "machine": platform.machine(), "compiler": cc,
        "flags": FLAGS, "jobs": a.jobs,
        "complete_bytes": "archive plus gzip -9 of the one-file C source; the same program decodes",
        "builds": builds, "inputs": inputs, "results": rows}, indent=1) + "\n")
    return 0 if all(r.get("exact") for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
