"""Build self-contained SR01 archives. Readers never receive these Python objects."""

from collections import Counter
from struct import pack
import zstandard as zstd


def pairs(seq):
    return zip(seq, seq[1:])


def apply(rows, pair, token):
    a, b = pair
    for chunks in rows:
        for j, seq in enumerate(chunks):
            if a not in seq or b not in seq:
                continue
            i = 0
            new = []
            while i < len(seq):
                if seq[i] == a and i + 1 < len(seq) and seq[i + 1] == b:
                    new.append(token)
                    i += 2
                else:
                    new.append(seq[i])
                    i += 1
            chunks[j] = new


def train(rows, start, count, shared=False):
    # Unmerged byte terminals are negative (-1-byte) during core learning.
    rules = []
    for i in range(count):
        hist = Counter()
        support = Counter()
        for chunks in rows:
            h = Counter(p for seq in chunks for p in pairs(seq) if min(p) >= 0)
            hist.update(h)
            if shared:
                support.update(h.keys())
        pair = min(
            (p for p in hist if hist[p] >= 3 and (not shared or support[p] >= 2)),
            key=lambda p: (-hist[p], p),
            default=None,
        )
        if pair is None:
            break
        rules.append(pair)
        apply(rows, pair, start + i)
    return rules


def bank(chars, rules, flat=False):
    head = pack("<HH", len(chars), len(rules)) + bytes(chars)
    if not flat:
        return head + bytes(i for pair in rules for i in pair)
    words = [bytes([b]) for b in chars]
    for a, b in rules:
        words.append(words[a] + words[b])
    pool = bytearray()
    offsets = [0]
    for w in words[len(chars) :]:
        pool.extend(w)
        offsets.append(len(pool))
    return head + pack(f"<{len(offsets)}H", *offsets) + pool


def bits(seq, width):
    value = 0
    for t in reversed(seq):
        if not 0 <= t < 1 << width:
            raise ValueError(t)
        value = (value << width) | t
    return value.to_bytes((len(seq) * width + 7) // 8, "little")


def vocabulary(files, split, kind, limit):
    alphabet = [set(data) for data in files.values()]
    if kind == "local":
        common = []
    elif kind == "core":
        common = sorted(
            k for k, v in Counter(x for s in alphabet for x in s).items() if v >= 2
        )
    else:
        common = sorted(set.union(*alphabet))
    local = [sorted(s.difference(common)) for s in alphabet]
    room = limit - len(common) - max(map(len, local))
    if room < 0:
        raise ValueError("alphabet exceeds ID budget")
    ids = {b: i for i, b in enumerate(common)}
    rows = [
        [[ids.get(b, -1 - b) for b in chunk] for chunk in chunks] for chunks in split
    ]
    count = {"local": 0, "core": min(32, room)}.get(kind, room)
    rules = train(rows, len(common), count, kind == "core")
    prefix = len(common) + len(rules)
    shared = bank(common, rules, kind == "flat") if prefix else b""
    outputs = []
    for chars, chunks in zip(local, rows):
        table = {-1 - c: i + prefix for i, c in enumerate(chars)}
        chunks = [[table.get(t, t) for t in seq] for seq in chunks]
        start = prefix + len(chars)
        extension = b""
        more = []
        if kind in ("core", "local"):
            more = train([chunks], start, limit - start)
            extension = bank(chars, more)
        width = max(1, (start + len(more) - 1).bit_length())
        outputs.append((extension, [bits(seq, width) for seq in chunks]))
    return shared, outputs


def encode(files, size, kind, limit=256):
    split = [[x[i : i + size] for i in range(0, len(x), size)] for x in files.values()]
    shared = b""
    if kind in ("zstd", "trained", "raw"):
        dictionary = None
        if kind == "trained":
            samples = [
                x[i : i + 256] for x in files.values() for i in range(0, len(x), 256)
            ]
            dictionary = zstd.train_dictionary(1024, samples, threads=0)
            shared = dictionary.as_bytes()
        comp = zstd.ZstdCompressor(level=19, dict_data=dictionary)
        outputs = [
            (b"", chunks if kind == "raw" else list(map(comp.compress, chunks)))
            for chunks in split
        ]
    else:
        shared, outputs = vocabulary(files, split, kind, limit)
    codec = {
        "raw": 0,
        "zstd": 1,
        "trained": 2,
        "flat": 3,
        "global": 4,
        "core": 4,
        "local": 4,
    }[kind]
    header = pack("<4sBHHI", b"SR01", codec, size, len(files), len(shared))
    start = len(header) + sum(14 + len(name.encode()) for name in files) + len(shared)
    directory = bytearray()
    bodies = bytearray()
    for (name, data), (extra, chunks) in zip(files.items(), outputs):
        path = name.encode()
        index = start + len(bodies) + len(extra)
        directory.extend(
            pack("<H", len(path)) + path + pack("<III", len(data), len(extra), index)
        )
        offsets = [index + 4 * (len(chunks) + 1)]
        for c in chunks:
            offsets.append(offsets[-1] + len(c))
        bodies.extend(extra + pack(f"<{len(offsets)}I", *offsets) + b"".join(chunks))
    return header + directory + shared + bodies
