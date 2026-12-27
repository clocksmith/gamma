"""Actual tuning bytes and inverse checks for the non-neural controls."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from mapping import B, END, SPEC, digest, learn, parse, require
from ledger import C2, KS, region, row

TOTAL = 1 << 16
TOP = 1 << 48
MASK = (1 << 56) - 1


def frequencies(counts):
    if not any(counts):
        counts = [1]*len(counts)
    n = sum(counts)
    freq = [1 + c * (TOTAL - len(counts)) // n for c in counts]
    freq[counts.index(max(counts))] += TOTAL - sum(freq)
    return freq


def encode(intervals):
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

    for start, end in intervals:
        unit = width >> 16
        low += unit * start
        width = unit * (end-start)
        while width < TOP:
            width <<= 8
            shift()
    for _ in range(8):
        shift()
    return bytes(out)


class Reader:
    def __init__(self, stream):
        require(len(stream) >= 8 and stream[0] == 0, "range header")
        self.stream = stream
        self.code = int.from_bytes(stream[:8], "big")
        self.width, self.pos = MASK, 8

    def take(self, cdf):
        unit = self.width >> 16
        value = self.code // unit
        require(value < TOTAL, "range value")
        token = bisect_right(cdf, value) - 1
        self.code -= unit * cdf[token]
        self.width = unit * (cdf[token+1] - cdf[token])
        while self.width < TOP:
            require(self.pos < len(self.stream), "truncated")
            self.width <<= 8
            self.code = (self.code << 8) | self.stream[self.pos]
            self.pos += 1
        return token

    def finish(self):
        require(self.pos == len(self.stream) and self.code == 0, "noncanonical ending")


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
    for start, end in intervals:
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
    return stream


def measure(config, tool, raw, halves, root, assets, dictionary=None):
    stream = backend(tool, raw, root, dictionary)
    left, right = halves
    history = {label: region(backend(tool, data, root, dictionary))
               for label, data in (("both", left+right), ("left", left), ("right", right))}
    return row(config, len(stream), assets, history, streamSha256=digest(stream))


def traditional(train, tune, root):
    halves = train[:1000000], train[1000000:]
    for arm, tool in (("C1", "zstd"), ("C3", "xz")):
        yield measure((arm,), tool, tune, halves, root, {})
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
            rec = measure(("C2", c, d), "zstd", tune, halves, root,
                          {"dictionary": dictionary}, path)
            yield dict(rec, samples=len(chunks))


def rank_data(codes, ids):
    out = bytearray()
    for token in ids:
        out.extend(codes[token])
    return out


def ranked(train, tune, root, vocab, tr, tu):
    counts = Counter(tr)
    order = sorted(range(B), key=lambda i: (-counts[i], i))
    rank = struct.pack("<1024H", *order)
    assets = {"B": vocab.regions["B"], "rank": rank}
    sides = [parse(side, vocab.words) for side in (train[:1000000], train[1000000:])]
    for k in KS:
        codes = rank_codes(order, k)
        raw = rank_data(codes, tu)
        halves = [rank_data(codes, ids) for ids in sides]
        require(restore(unrank(raw, struct.unpack("<1024H", rank), k), vocab.words)
                == tune, "rank inverse")
        for arm, tool in (("C4a", "zstd"), ("C4b", "xz")):
            yield measure((arm,k), tool, raw, halves, root, assets)


def tables(actions, counts):
    cdfs, wire = {}, bytearray()
    for prefix, legal in actions.items():
        freq = frequencies([counts[prefix][i] for i in legal])
        cdf = list(accumulate(freq, initial=0))
        require(cdf[-1] == TOTAL and min(freq) > 0, "frequency allocation")
        cdfs[prefix] = cdf
        wire.extend(struct.pack(f"<{len(legal)}H", *cdf[:-1]))
    return cdfs, bytes(wire)


def read_tables(actions, wire):
    result, pos = {}, 0
    for prefix, legal in actions.items():
        cdf = (*struct.unpack_from(f"<{len(legal)}H", wire, pos), TOTAL)
        require(cdf[0] == 0 and all(a < b for a, b in zip(cdf, cdf[1:])), "CDF")
        result[prefix] = cdf
        pos += 2*len(legal)
    require(pos == len(wire), "CDF length")
    return result


def static(vocab, tr, tu, tune, trie):
    actions = vocab.forks if trie else {(): tuple(range(B))}
    counts = {prefix: Counter() for prefix in actions}
    for i, n in Counter(tr).items():
        for p, a in (vocab.choices[i] if trie else [((), i)]):
            counts[p][a] += n
    cdfs, wire = tables(actions, counts)
    intervals = {p: {a: (cdfs[p][j], cdfs[p][j+1]) for j,a in enumerate(legal)}
                 for p,legal in actions.items()}
    routes = [[intervals[p][a] for p,a in (vocab.choices[i] if trie else [((),i)])]
              for i in range(B)]
    events = sum(len(routes[i]) for i in tu)
    stream = encode(pair for token in tu for pair in routes[token])
    reader = Reader(stream)
    decoded = bytearray()
    starts = read_tables(actions, wire)
    used = 0
    for original in tu:
        prefix = ()
        while True:
            if prefix in starts:
                a = actions[prefix][reader.take(starts[prefix])]
                used += 1
            else:
                a, = vocab.nodes[prefix]
            if not trie or a == END:
                token = vocab.nodes[prefix][END] if trie else a
                require(original == token, "static ID")
                decoded.extend(vocab.words[token])
                break
            prefix += (a,)
    reader.finish()
    require(decoded == tune and used == events, "static inverse")
    regions = vocab.regions if trie else {"B": vocab.regions["B"]}
    return row(("C5T" if trie else "C5",), len(stream), dict(regions, cdf=wire),
               streamSha256=digest(stream), events=events, tokens=len(tu))


def run(train, tune, exe):
    versions = {}
    for tool in ("zstd", "xz"):
        version = subprocess.check_output([tool, "--version"], text=True).splitlines()[0]
        require(re.findall(r"\d+\.\d+\.\d+", version) == [SPEC["arch"][tool]], version)
        versions[tool] = version
    vocab = learn(exe, train)
    tr, tu = vocab.tokenize(train), vocab.tokenize(tune)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rows = []
        for series in (traditional(train, tune, root), ranked(train, tune, root, vocab, tr, tu),
                       (static(vocab, tr, tu, tune, mode) for mode in (False, True))):
            for rec in series:
                print(rec["config"], "roundtrip", rec["payload"], flush=True)
                rows.append(dict(rec, tools=versions, roundtrip=digest(tune)))
    return rows
