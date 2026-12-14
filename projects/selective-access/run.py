"""Measure real archives with an isolated reader, retaining exact range ledgers."""

from collections import Counter
import csv
from itertools import permutations
import json
from math import log2
import platform
from pathlib import Path
import sys
import zstandard
from corpus import corpus, digest
from reader import Reader
from writer import encode


def verify(blob, files):
    r = Reader(blob, True)
    if list(r.files) != list(files):
        raise ValueError("directory")
    for name, x in files.items():
        if r.read(name, 0, len(x)) != x:
            raise ValueError(name)
    if sum(r.io.cost.values()) != len(blob):
        raise ValueError("unaccounted archive bytes")
    return dict(r.io.cost)


def measure(blob, group, query, dense):
    traces = {}
    for name, (data, start, end) in group.items():
        if query == "64B":
            end = min(start + 64, len(data))
        r = Reader(blob, dense)
        if r.read(name, start, end) != data[start:end]:
            raise ValueError(name)
        traces[name] = (r.io.seen, r.io.cost, r.io.ranges)
    for a, b in permutations(group, 2):
        seen, cold, _ = traces[a]
        other, solo, rb = traces[b]
        warm = Counter()
        # Charge the union in request order even for partially overlapping
        # reads of adjacent offsets. Replay against a retained interval cache.
        cached = seen.copy()
        for kind, at, n, _ in rb:
            warm[kind] += cached.count(0, at, at + n)
            cached[at : at + n] = b"\1" * n
        if (
            sum(warm.values()) + sum(cold.values())
            != (
                int.from_bytes(seen, "little") | int.from_bytes(other, "little")
            ).bit_count()
        ):
            raise ValueError("cache ledger")
        row = dict(
            first=a,
            second=b,
            cold=sum(cold.values()),
            warm=sum(warm.values()),
            reused=sum(solo.values()) - sum(warm.values()),
        )
        for phase, cost in [("first", cold), ("second", warm)]:
            row.update(
                {
                    phase + "_" + k: cost[k]
                    for k in ("directory", "index", "shared", "local", "payload")
                }
            )
        yield row


def stats(x, peers):
    counts = Counter(x)
    entropy = -sum((k / len(x)) * log2(k / len(x)) for k in counts.values())
    seen = set(p for y in peers for p in zip(y, y[1:]))
    repeat = sum(p in seen for p in zip(x, x[1:])) / (len(x) - 1)
    return dict(entropy=entropy, repeat=repeat)


def table(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(out):
    art = out / "archives"
    art.mkdir(exist_ok=True)
    inventory = {}
    meta = {}
    summary = []
    rows = []
    for name, group in corpus(out):
        files = {n: x for n, (x, _, _) in group.items()}
        meta[name] = {
            n: dict(
                size=len(x),
                sha256=digest(x),
                start=a,
                end=b,
                **stats(x, [z for k, z in files.items() if k != n]),
            )
            for n, (x, a, b) in group.items()
        }
        for size in (256, 1024, 4096):
            print(name, size, flush=True)
            for kind in ("raw", "zstd", "trained", "flat", "global", "local", "core"):
                for lim in (
                    [128, 256] if kind in ("flat", "global", "local", "core") else [0]
                ):
                    key = f"{name}-{size}-{kind}-{lim}"
                    blob = encode(files, size, kind, lim)
                    path = art / (key + ".sr")
                    path.write_bytes(blob)
                    data = path.read_bytes()
                    inventory[key] = dict(
                        size=len(data), sha256=digest(data), cost=verify(data, files)
                    )
                    for dense in [False, True] if lim else [False]:
                        for workload in ["diff", "64B"]:
                            config = dict(
                                package=name,
                                block=size,
                                codec=kind,
                                limit=lim,
                                policy="dense" if dense else "ranges",
                                query=workload,
                                stored=len(blob),
                            )
                            costs = list(measure(data, group, workload, dense))
                            rows.extend({**config, **row} for row in costs)
                            summary.append(
                                {
                                    **config,
                                    **{
                                        k: sum(c[k] for c in costs) / len(costs)
                                        for k in ["cold", "warm", "reused"]
                                    },
                                }
                            )
    for file, contents in [
        ("files", meta),
        ("archives", inventory),
        (
            "runtime",
            dict(
                python=platform.python_version(),
                zstandard=zstandard.__version__,
                libzstd=zstandard.ZSTD_VERSION,
            ),
        ),
    ]:
        (out / (file + ".json")).write_text(json.dumps(contents, indent=2) + "\n")
    table(out / "summary.csv", summary)
    table(out / "pairs.csv", rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
