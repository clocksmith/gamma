"""Fixed wire identities and comparators, in the order of PLAN section 9."""

import hashlib
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "enwik9-regime-audit-v1"
V2 = ROOT.parent / "enwik9-dict-neural-pilot-v2"
PLAN = "7f4a85f042ea97aa0d0a0561914c48e9cf78dbd61776bc766c441b8c50cee85a"
E3 = "b0fc21a6c4142143fdc91aefcdd681a280e27bc5912381a4d6c3979368890746"
CLASSES = "032b90085873bc40df3651d7cf47b6e7a86e0f36f0550f6f2e3bbafe13f4a18c"
TRAIN = "f35c97c117cef50d6650f334befce5415f727139e28d2ff6524e05f1d90bbc68"
TUNE = "6afaf6e59882da65a7c0cf55509af11cc78808a123af3b7bb6aee790338105bc"
S320 = "2e90c66b005ca36e39611a68950381c3e77265582d96c04cc85c7dd4a7db8c9c"
B1024 = "e321da600f170047942c64ec01b2923b6717ffa86c4a9d2058731cf5c303aff8"
REGIONS = ("B", "S", "tree", "clusters")
VOCAB = [
    (0, 256),
    (1, 320),
    (1, 512),
    (1, 1024),
    (1, 2048),
    (1, 4096),
    (1, 8192),
    (2, 512),
    (2, 1024),
    (2, 4096),
    (3, 2048),
    (3, 8192),
]
H = [(4, 4), (4, 6), (6, 5)]
C = [*H, (6, 6), (11, 6), (9, 5)]
FULL = {"X1": (2, 7), "X2": (4, 7), "X3": (5, 1)}
MASK = {"Xa": 1, "Xb": 3, "Xc": 5, "Xd": 4, "Xe": 2}
CONDITIONS = ("cold", "warm")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, what):
    if not ok:
        raise ValueError(what)


def grid(selected=None):
    # (broad flat index, small flat index, tree type, log2 fanout, mapping asset)
    g = {f"F{i}": (i, None, 0, 0, None) for i in range(12)}
    for tag, tree, pairs in [
        ("N", 1, [(3, 1), (4, 0), (5, 2), (6, 3)]),
        ("L", 2, [(4, 7), (6, 8), (8, 1), (9, 2), (10, 1), (11, 2)]),
    ]:
        for i, (b, s) in enumerate(pairs, 1):
            g[tag + str(i)] = (b, s, tree, 0, None)
    for tag, tree, pairs in [("H", 3, H), ("C", 4, C)]:
        for i, (b, k) in enumerate(pairs, 1):
            key = tag + str(i)
            g[key] = (b, None, tree, k, key)
    g["R1"], g["R2"] = g["F4"], g["C2"]
    for key in [*FULL, *MASK]:
        if key in MASK and not selected:
            continue
        c, s = FULL[selected if key in MASK else key]
        b, k = C[c - 1]
        mask = MASK.get(key, 7)
        g[key] = (
            b if mask & 3 else None,
            s if mask & 4 else None,
            0,
            k if mask & 2 else 0,
            "C" + str(c) if mask & 2 else None,
        )
    return g


def regions(row):
    b, s, t, k, m = row
    small = None if s is None else ("size" if t == 1 else "F") + str(s)
    return (f"F{b}" if b else None, small, m if t == 3 else None, m if k and t != 3 else None)


def header(key, g, n, nt, split, parts):
    b, s, t, k, _ = g[key]
    if key.startswith("X"):
        mode = MASK.get(key, 7) + (8 if b is not None and VOCAB[b][0] == 3 else 0)
        head = b"E9R\1" + bytes([mode, 0, k, 22])
    else:
        head = b"E9T\1" + bytes([list(g).index(key), t, k, 1 if key.startswith("R") else 2])
    return (head + struct.pack("<7I", n, nt, split, *map(len, parts))).ljust(128, b"\0") + b"".join(
        parts
    )


def pick_x(totals):
    return min(
        (a for a in FULL if a in totals), key=lambda a: (*totals[a], list(FULL).index(a)), default=None
    )
