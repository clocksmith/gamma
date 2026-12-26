"""Actual tuning bytes and inverse checks for the non-neural controls."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from contract import C2, DICTS, K, SPEC, digest, learn, parse, require, row

TOTAL = 1 << 16
TOP = 1 << 48
MASK = (1 << 56) - 1


def frequencies(counts):
    n = sum(counts)
    freq = [1 + c * (TOTAL - len(counts)) // n for c in counts]
    freq[counts.index(max(counts))] += TOTAL - sum(freq)
    return freq


def encode(ids, freq):
    cdf = list(accumulate(freq, initial=0))
    require(cdf[-1] == TOTAL and min(freq) > 0, "frequencies")
    low, width, cache, pending = 0, MASK, 0, 0
    out = bytearray()

    def shift():
        nonlocal low, cache, pending
        carry = low >> 56
        if low < 255 * TOP or carry:
            out.append(cache + carry)
            out.extend(bytes([(255 + carry) & 255]) * pending)
            cache = (low >> 48) & 255
            pending = 0
        else:
            pending += 1
        low = (low << 8) & MASK

    for token in ids:
        unit = width >> 16
        low += unit * cdf[token]
        width = unit * freq[token]
        while width < TOP:
            width <<= 8
            shift()
    for _ in range(8):
        shift()
    return bytes(out)


def decode(stream, freq, n):
    cdf = list(accumulate(freq, initial=0))
    require(cdf[-1] == TOTAL and min(freq) > 0, "frequencies")
    require(len(stream) >= 8 and stream[0] == 0, "range header")
    code = int.from_bytes(stream[:8], "big")
    width, pos = MASK, 8
    for _ in range(n):
        unit = width >> 16
        value = code // unit
        require(value < TOTAL, "range value")
        token = bisect_right(cdf, value) - 1
        yield token
        code -= unit * cdf[token]
        width = unit * freq[token]
        while width < TOP:
            require(pos < len(stream), "truncated")
            width <<= 8
            code = (code << 8) | stream[pos]
            pos += 1
    require(pos == len(stream) and code == 0, "noncanonical ending")


def rank_codes(order, k):
    codes = [None] * len(order)
    for rank, token in enumerate(order):
        codes[token] = (bytes([rank]) if rank < k else
                        bytes([k + (rank-k)//256, (rank-k) % 256]))
    return codes


def unrank(data, order, k):
    it = iter(data)
    for b in it:
        if b < k:
            r = b
        else:
            low = next(it, None)
            require(low is not None, "incomplete rank")
            r = k + (b-k)*256 + low
        require(r < len(order), "rank out of bounds")
        yield order[r]


def restore(ids, words):
    data = bytearray()
    for token in ids:
        data.extend(words[token])
    return data


def backend(tool, raw, root, dictionary=None):
    src = root / "input"
    src.write_bytes(raw)
    opt = ["-D", dictionary] if dictionary else []
    level = "-19" if tool == "zstd" else "-9e"
    common = [tool, "-T1", "-q", "-c", *opt]
    stream = subprocess.check_output([*common, level, src])
    decoded = subprocess.check_output([*common, "-d"], input=stream)
    require(decoded == raw, "backend roundtrip")
    return stream, decoded


def measure(config, stream, regions, **info):
    return row(config, len(stream), regions, streamSha256=digest(stream), **info)


def conventional(train, tune, root):
    rows = []
    for arm, tool in (("C1", "zstd"), ("C3", "xz")):
        stream, _ = backend(tool, tune, root)
        rows.append(measure((arm,), stream, {}))
    for c in C2["chunkBytes"]:
        chunks = []
        for i in range(0, len(train), c):
            path = root / f"sample-{i:07d}"
            path.write_bytes(train[i:i+c])
            chunks.append(path)
        for d in C2["maxdictBytes"]:
            path = root / f"dict-{c}-{d}"
            subprocess.run(["zstd", "--train", "-T1", "-q", f"--maxdict={d}",
                            *chunks, "-o", path], check=True)
            dictionary = path.read_bytes()
            require(0 < len(dictionary) <= d, "dictionary size")
            stream, _ = backend("zstd", tune, root, path)
            rows.append(measure(("C2", c, d), stream, {"dictionary": dictionary},
                                samples=len(chunks)))
    return rows


def tokenized(train, tune, exe, mode, v, root):
    vocab, words = learn(exe, train, mode, v)
    counts = Counter(parse(train, words))
    ids = parse(tune, words)
    order = sorted(range(v), key=lambda i: (-counts[i], i))
    wire = f"<{v}H"
    table = struct.pack(wire, *order)
    rows = []
    for k in K:
        codes = rank_codes(order, k)
        raw = bytearray()
        for token in ids:
            raw.extend(codes[token])
        for arm, tool in (("C4a", "zstd"), ("C4b", "xz")):
            stream, decoded = backend(tool, raw, root)
            tokens = unrank(decoded, struct.unpack(wire, table), k)
            require(restore(tokens, words) == tune, "rank roundtrip")
            rows.append(measure((arm, mode, v, k), stream, {"vocab": vocab, "rank": table}))
    freq = frequencies([counts[i] for i in range(v)])
    cdf = struct.pack(wire, *accumulate(freq[:-1], initial=0))
    starts = (*struct.unpack(wire, cdf), TOTAL)
    stream = encode(ids, freq)
    decoded = decode(stream, [b-a for a, b in zip(starts, starts[1:])], len(ids))
    require(restore(decoded, words) == tune, "range roundtrip")
    rows.append(measure(("C5", mode, v), stream, {"vocab": vocab, "cdf": cdf}))
    return rows


def run(train, tune, exe):
    versions = {}
    for tool in ("zstd", "xz"):
        version = subprocess.check_output([tool, "--version"], text=True).splitlines()[0]
        require(re.findall(r"\d+\.\d+\.\d+", version) == [SPEC["arch"][tool]], version)
        versions[tool] = version
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rows = conventional(train, tune, root)
        for mode, v in DICTS:
            print(mode, v, flush=True)
            rows.extend(tokenized(train, tune, exe, mode, v, root))
    for r in rows:
        r["tools"] = versions
        r["roundtripSha256"] = digest(tune)
    return rows
