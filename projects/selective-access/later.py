"""Disjoint later requests on the original archives. Never refit the banks."""

import difflib
import json
from pathlib import Path
from itertools import combinations, product
from collections import defaultdict
import sys
from corpus import PACKAGES, source, digest
from reader import Reader
from run import table


def fetch(blob, requests, files):
    reader = Reader(blob)
    for path, start, end in requests:
        if reader.read(path, start, end) != files[path][start:end]:
            raise ValueError("wrong slice")
    return sum(reader.io.cost.values())


def score(out):
    meta = json.loads((out / "files.json").read_bytes())
    archives = json.loads((out / "archives.json").read_bytes())
    rows = []
    for pkg, old, new in PACKAGES:
        older, _ = source(pkg, old, out)
        files, _ = source(pkg, new, out)
        visits = defaultdict(list)
        banks = {}
        for kind in ["core-256", "global-256", "zstd-0"]:
            label = f"{pkg}-256-{kind}"
            blob = (out / "archives" / (label + ".sr")).read_bytes()
            if digest(blob) != archives[label]["sha256"]:
                raise ValueError("unexpected archive")
            banks[kind.split("-")[0]] = blob
        for name, m in meta[pkg].items():
            y = files[name].splitlines(True)
            diff = difflib.SequenceMatcher(None, older[name].splitlines(True), y)
            for h in diff.get_grouped_opcodes(3):
                start = sum(map(len, y[: h[0][3]]))
                end = sum(map(len, y[: h[-1][4]]))
                if start < end and start // 256 > (m["end"] - 1) // 256:
                    visits[name].append((name, start, end))
        print(pkg, len(visits), sum(map(len, visits.values())))
        for a, b in combinations(visits, 2):
            for x, y in product(visits[a], visits[b]):
                blocks = sum((e - 1) // 256 - s // 256 + 1 for _, s, e in (x, y))
                cost = {k: fetch(blob, [x, y], files) for k, blob in banks.items()}
                rows.append(
                    dict(
                        package=pkg,
                        first=a,
                        start=x[1],
                        end=x[2],
                        second=b,
                        start2=y[1],
                        end2=y[2],
                        blocks=blocks,
                        predict=int(blocks >= 7),
                        **cost,
                    )
                )
    for name in ("global", "zstd"):
        for pred in (0, 1):
            margins = [r[name] - r["core"] for r in rows if r["predict"] == pred]
            print(name, pred, len(margins), sum(m > 0 for m in margins), sum(margins))
    table(out / "later.csv", rows)


if __name__ == "__main__":
    score(Path(sys.argv[1]))
