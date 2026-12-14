"""Exploratory controls on the same pinned inputs."""

import json
from pathlib import Path
from statistics import mean
from struct import pack
import sys
from corpus import corpus, digest
from reader import Reader
from writer import encode
from run import table, verify, measure


def direct(files):
    base = 13 + sum(14 + len(k.encode()) for k in files)
    header = pack("<4sBHHI", b"SR01", 5, 0, len(files), 0)
    data = bytearray()
    for k, v in files.items():
        name = k.encode()
        header += (
            pack("<H", len(name)) + name + pack("<III", len(v), 0, base + len(data))
        )
        data.extend(v)
    return header + data


def run(out):
    rows = []
    for name, group in corpus(out):
        files = {k: v[0] for k, v in group.items()}
        for block in (0, 128, 384, 512, 640, 768, 896, 1536, 2048, 8192):
            for kind in ("zstd", "trained") if block else ("direct",):
                blob = encode(files, block, kind) if block else direct(files)
                verify(blob, files)
                for workload in ["diff", "64B"]:
                    costs = list(measure(blob, group, workload, False))
                    rows.append(
                        dict(
                            package=name,
                            block=block,
                            codec=kind,
                            query=workload,
                            stored=len(blob),
                            sha256=digest(blob),
                            cold=mean(c["cold"] for c in costs),
                            warm=mean(c["warm"] for c in costs),
                        )
                    )
    table(out / "sensitivity.csv", rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
