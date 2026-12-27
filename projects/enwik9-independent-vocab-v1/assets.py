"""Build train-only assets and independent reference token streams."""

from array import array
from collections import Counter
import heapq
import json
from pathlib import Path
import re
import struct
import sys

from grid import B1024, H, S320, VOCAB, V2, digest, require

sys.path.insert(0, str(V2))
from mapping import parse  # noqa: E402

UNIT = re.compile(rb"&(?:[A-Za-z]{2,8}|#[0-9]{1,6});| ?[A-Za-z]+| ?[\x80-\xff]+|[0-9]+|.", re.DOTALL)
BYTES = [bytes([i]) for i in range(256)]


def le(n):
    return struct.pack("<H", n)


def pack(words):
    return le(len(words)) + b"".join(bytes([len(w)]) + w for w in words[256:])


def unpack(wire, literal=False):
    (n,) = struct.unpack_from("<H", wire)
    words = BYTES.copy()
    if literal:
        i = 2
        while i < len(wire):
            size = wire[i]
            words.append(wire[i + 1 : i + 1 + size])
            i += 1 + size
        check = pack(words)
    else:
        check = bytearray(le(n))
        for a, b in struct.iter_unpack("<HH", wire[2:]):
            words.append(words[a] + words[b])
            check.extend(le(a) + le(b))
    require(
        256 <= n <= 8192
        and n == len(words) == len(set(words))
        and wire == check
        and all(2 <= len(w) <= 16 for w in words[256:]),
        "vocabulary",
    )
    return words


def units(raw):
    pieces = [m[0] for m in UNIT.finditer(raw)]
    require(b"".join(pieces) == raw, "unit boundaries")
    return pieces


def d3(raw):
    c = Counter(w for w in units(raw) if 2 <= len(w) <= 16)
    ranked = sorted((w for w in c if c[w] >= 2), key=lambda w: (-c[w] * (len(w) - 1), -c[w], w))
    return BYTES + ranked[: 8192 - 256]


def tokenize(raw, words, segmented):
    if segmented:
        # Parse each distinct unit once. Exact membership wins automatically.
        pieces = units(raw)
        trie = {}
        for i, w in enumerate(words):
            node = trie
            for ch in w:
                node = node.setdefault(ch, {})
            node[None] = i

        def one(w):
            out = []
            i = 0
            while i < len(w):
                node = trie
                j = i
                while j < len(w) and w[j] in node:
                    node = node[w[j]]
                    if None in node:
                        best = node[None]
                    j += 1
                out.append(best)
                i += len(words[best])
            return out

        cache = {w: one(w) for w in set(pieces)}
        ids = array("H", (t for w in pieces for t in cache[w]))
    else:
        ids = parse(raw, words)
    require(b"".join(words[t] for t in ids) == raw, "token inverse")
    return ids


def huffman(counts, a):
    h = [(v + 1, i, i) for i, v in enumerate(counts)]
    for i in range((1 - len(counts)) % (a - 1)):
        h.append((0, len(counts) + i, None))
    heapq.heapify(h)
    while len(h) > 1:
        group = [heapq.heappop(h) for _ in range(a)]
        heapq.heappush(
            h,
            (
                sum(t[0] for t in group),
                min(t[1] for t in group),
                [t[2] for t in group if t[2] is not None],
            ),
        )
    return h[0][2]


def serialize(tree):
    return (
        bytes([len(tree)])
        + b"".join(le(t if isinstance(t, int) else 65535) for t in tree)
        + b"".join(serialize(t) for t in tree if isinstance(t, list))
    )


def tree_check(wire, n, a):
    i = 0
    depths = {}

    def read(d):
        nonlocal i
        m = wire[i]
        require(1 <= m <= a and d <= 17, "H fanout/depth")
        entries = list(struct.unpack_from(f"<{m}H", wire, i + 1))
        i += 1 + 2 * m
        for j, t in enumerate(entries):
            if t == 65535:
                entries[j] = read(d + 1)
            else:
                require(t < n and t not in depths, "H leaf")
                depths[t] = d
        return entries

    require(serialize(read(1)) == wire and i == len(wire) and len(depths) == n, "H inverse")
    return dict(Counter(depths.values()))


def clusters(wire, n, k):
    require(len(wire) * 8 == n * k, "cluster size")
    value = int.from_bytes(wire, "little")
    ids = [(value >> (k * i)) & ((1 << k) - 1) for i in range(n)]
    check = sum(c << (k * i) for i, c in enumerate(ids))
    require(check.to_bytes(len(wire), "little") == wire, "cluster inverse")
    return ids


def reference(dest, train, tune):
    require(sys.byteorder == "little" and array("H").itemsize == 2, "u16 reference")
    bank = {}
    for d in (1, 2):
        wire = (dest / f"D{d}").read_bytes()
        bank[d] = (unpack(wire), wire)
    ref = (dest / "ref").read_bytes()
    nr = len(unpack(ref))
    require(nr == min(len(bank[2][0]), 1024) and ref[2:] == bank[2][1][2 : len(ref)], "D2 reference")
    require(
        digest(le(320) + bank[1][1][2:258]) == S320 and digest(pack(bank[1][0][:1024])) == B1024,
        "v2 G0",
    )
    bank[3] = (d3(train), None)
    bank[0] = (BYTES, None)
    log = dict(
        reached={d: len(w) for d, (w, _) in bank.items()},
        reference=digest(ref),
        referenceSize=nr,
        S320=S320,
        B1024=B1024,
        vocab={},
        depth={},
    )
    for i, (d, n) in enumerate(VOCAB):
        words, wire = bank[d]
        if n > len(words):
            continue
        words = words[:n]
        if i:
            part = pack(words) if d == 3 else le(n) + wire[2 : 2 + 4 * (n - 256)]
            require(unpack(part, d == 3) == words, "prefix")
            (dest / f"F{i}").write_bytes(part)
        if i <= 3:
            (dest / f"size{i}").write_bytes(le(n))
        entry = log["vocab"][f"F{i}"] = {}
        for name, data in [("train", train), ("tune", tune)]:
            ids = tokenize(data, words, d == 3)
            raw = ids.tobytes()
            entry[name] = dict(tokens=len(ids), sha256=digest(raw))
            (dest / f"F{i}.{name}").write_bytes(raw)
            if name == "train":
                counts = Counter(ids)
                for j, (b, k) in enumerate(H, 1):
                    if b == i:
                        tree = huffman([counts[t] for t in range(n)], 1 << k)
                        h = serialize(tree)
                        log["depth"][f"H{j}"] = tree_check(h, n, 1 << k)
                        (dest / f"H{j}").write_bytes(h)
    (dest / "builders.json").write_text(json.dumps(log))


if __name__ == "__main__":
    work = Path(sys.argv[1])
    reference(work, (work / "train").read_bytes(), (work / "tune").read_bytes())
