"""Read-only adapter to the pinned sampler, candidate codecs and wire oracle."""

import _bz2
import _lzma
import ctypes
import hashlib
import json
import platform
import random
import resource
import sys
import time
import types
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "enwiki9" / "tools"
SOURCE = (TOOLS / "monte_carlo_strategy_search.py").read_bytes()
PIN = "2d6e47627972a06955209186b2b65713d531368711ed9fde4c5378f11057d64b"
if hashlib.sha256(SOURCE).hexdigest() != PIN:
    raise RuntimeError("MCS1 source drift")

# Compile the verified bytes directly. Never load or create a cached module.
mcs = types.ModuleType("mcs")
mcs.__file__ = str(TOOLS / "monte_carlo_strategy_search.py")
sys.modules[mcs.__name__] = mcs
exec(compile(SOURCE, mcs.__file__, "exec"), mcs.__dict__)


def version(module, symbol):
    fn = getattr(ctypes.CDLL(module.__file__), symbol)
    fn.restype = ctypes.c_char_p
    return fn().decode("ascii")


def runtime():
    return dict(
        arch=platform.machine(), system=sys.platform, python=sys.version,
        zlib_build=zlib.ZLIB_VERSION, zlib_runtime=zlib.ZLIB_RUNTIME_VERSION,
        bz2=version(_bz2, "BZ2_bzlibVersion"),
        lzma=version(_lzma, "lzma_version_string"),
        codec_source_sha256=PIN,
    )


def recipes(seed, samples):
    rng = random.Random(seed)
    items = mcs.baseline_recipes()
    seen = {r.key() for r in items}
    while len(items) < 3 + samples:
        item = mcs.random_recipe(rng)
        # WM1 confuses high literals with word codes. Preserve draw order.
        item = mcs.Recipe(item.block_size, tuple(
            c for c in item.candidates if c.transform != "wordmap"
        ))
        if item.key() not in seen:
            items.append(item)
            seen.add(item.key())
    return [r.to_json() for r in items]


def compress_cells(data, jobs):
    rows = []
    with Path("cells.bin").open("xb") as output:
        for job in jobs:
            start = job["offset"]
            block = data[start:start + job["block_bytes"]]
            if len(block) != job["block_bytes"] or hashlib.sha256(block).hexdigest() != job["block_sha256"]:
                raise ValueError("incorrect block binding")
            candidate = mcs.Candidate.from_json(job["candidate"])
            wall = time.perf_counter_ns()
            cpu = time.process_time_ns()
            payload = candidate.compress(block)
            rows.append(dict(
                key=job["key"], cpu_ns=time.process_time_ns() - cpu,
                wall_ns=time.perf_counter_ns() - wall, payload_bytes=len(payload),
                payload_sha256=hashlib.sha256(payload).hexdigest(),
            ))
            output.write(payload)
    return rows


def check(data, wire):
    if mcs.unpack_archive(wire) != data:
        raise ValueError("roundtrip mismatch")


def run(command, req):
    if command == "schedule":
        return recipes(req["seed"], req["samples"])
    data = Path("slice.bin").read_bytes()
    if command == "cells":
        return compress_cells(data, req)
    if command == "verify":
        for index in range(req):
            check(data, Path(f"memo-{index}").read_bytes())
        return req
    if command == "reference":
        stats = []
        for index, spec in enumerate(req):
            wire, row = mcs.pack_archive(data, mcs.Recipe.from_json(spec))
            check(data, wire)
            Path(f"ref-{index}").write_bytes(wire)
            stats.append(row)
        return stats
    raise ValueError("unknown command")


if __name__ == "__main__":
    result = run(sys.argv[1], json.load(sys.stdin))
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(dict(
        result=result, runtime=runtime(), decoder_source_bytes=len(SOURCE),
        rss_bytes=rss if sys.platform == "darwin" else rss * 1024,
        cpu_ns=time.process_time_ns(),
    )))
