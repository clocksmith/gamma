"""Independent SR01 byte ledger and demand decoder. No imports from the experiment."""

from pathlib import Path
import csv, difflib, hashlib, json, struct, tarfile, itertools, collections
import zstandard as zs
import sys

if not __debug__:
    raise RuntimeError("Run the audit without -O")
root = Path(sys.argv[1])
meta = json.loads((root / "files.json").read_text())
src = {}
for pkg, (old, new) in {
    "pytest": ("8.3.5", "8.4.0"),
    "Django": ("5.1", "5.2"),
    "Sphinx": ("7.4.7", "8.0.2"),
}.items():

    def read(v):
        with tarfile.open(root / f"{pkg}-{v}.tar.gz", "r|gz") as t:
            return {
                f.name.split("/", 1)[1]: t.extractfile(f).read()
                for f in t
                if f.isfile() and f.name.endswith((".py", ".rst"))
            }

    a, b = read(old), read(new)
    selected = {}
    for p in sorted(
        a.keys() & b.keys(), key=lambda p: hashlib.sha256(p.encode()).digest()
    ):
        if not (512 <= len(b[p]) <= 8192 and a[p] != b[p]):
            continue
        try:
            x, y = [d[p].decode().splitlines(True) for d in (a, b)]
        except UnicodeError:
            continue
        h = next(
            g
            for g in difflib.SequenceMatcher(None, x, y).get_grouped_opcodes(3)
            if g[-1][4] > g[0][3]
        )
        s, e = (len("".join(y[:i]).encode()) for i in [h[0][3], h[-1][4]])
        m = meta[pkg][p]
        assert (s, e, len(b[p]), hashlib.sha256(b[p]).hexdigest()) == (
            m["start"],
            m["end"],
            m["size"],
            m["sha256"],
        )
        selected[p] = b[p]
        if len(selected) == 12:
            break
    assert list(selected) == list(meta[pkg])
    src[pkg] = selected
cats = "directory index shared local payload".split()


def extract(blob, path, start=0, end=None, dense=False):
    # All data for this read, including the directory, flows through take.
    seen = {c: set() for c in cats}

    def take(c, pos, count):
        assert 0 <= pos <= pos + count <= len(blob)
        seen[c].update(range(pos, pos + count))
        return blob[pos : pos + count]

    def num(c, pos, n=2):
        return int.from_bytes(take(c, pos, n), "little")

    magic, codec, size, nfiles, nshared = struct.unpack(
        "<4sBHHI", take("directory", 0, 13)
    )
    assert magic == b"SR01"
    off = 13
    byname = {}
    for _ in range(nfiles):
        n = num("directory", off)
        name = take("directory", off + 2, n).decode()
        byname[name] = struct.unpack("<III", take("directory", off + n + 2, 12))
        off += 14 + n
    assert len(byname) == nfiles
    length, nlocal, base = byname[path]
    end = length if end is None else end
    assert 0 <= start < end <= length
    banks = []
    count = 0
    if codec in (3, 4):
        for tag, addr, n in [
            ("shared", off, nshared),
            ("local", base - nlocal, nlocal),
        ]:
            if n:
                if dense:
                    take(tag, addr, n)
                leaves, rules = struct.unpack("<HH", take(tag, addr, 4))
                banks.insert(0, (count, tag, addr + 4, leaves, rules))
                count += leaves + rules
        width = max(1, (count - 1).bit_length())
        memo = {}

        def expand(t):
            assert 0 <= t < count
            if t in memo:
                return memo[t]
            first, tag, addr, leaves, rules = next(b for b in banks if b[0] <= t)
            j = t - first
            if j < leaves:
                word = take(tag, addr + j, 1)
            else:
                ptr = addr + leaves + 2 * (j - leaves)
                if codec == 3:
                    lo, hi = struct.unpack("<HH", take(tag, ptr, 4))
                    assert hi > lo
                    word = take(tag, addr + leaves + 2 * (rules + 1) + lo, hi - lo)
                else:
                    u, v = take(tag, ptr, 2)
                    assert max(u, v) < t
                    word = expand(u) + expand(v)
            memo[t] = word
            return word

    if codec in (1, 2):
        dic = (
            zs.ZstdCompressionDict(take("shared", off, nshared)) if codec == 2 else None
        )
    result = bytearray()
    for i in range(start // size, 1 + (end - 1) // size):
        begin, stop = struct.unpack("<II", take("index", base + 4 * i, 8))
        block = take("payload", begin, stop - begin)
        expected = min(size, length - i * size)
        if codec == 0:
            decoded = block
        elif codec in (1, 2):
            decoded = zs.ZstdDecompressor(dict_data=dic).decompress(
                block, allow_extra_data=False
            )
        else:
            decoded = bytearray()
            value = bits = position = 0
            while len(decoded) < expected:
                if bits < width:
                    value |= block[position] << bits
                    bits += 8
                    position += 1
                decoded.extend(expand(value & ((1 << width) - 1)))
                bits -= width
                value >>= width
            assert position == len(block) and value == 0
        assert len(decoded) == expected
        result.extend(decoded[max(0, start - i * size) : end - i * size])
    u = set().union(*seen.values())
    assert len(u) == sum(map(len, seen.values()))
    return bytes(result), seen, (size, codec, nfiles)


rows = collections.defaultdict(dict)
with (root / "pairs.csv").open() as f:
    for row in csv.DictReader(f):
        k = "-".join(row[c] for c in ["package", "block", "codec", "limit"])
        key = (row["query"], row["policy"], row["first"], row["second"])
        assert key not in rows[k]
        rows[k][key] = row
errors = collections.Counter()
stats = collections.Counter()
for file in sorted((root / "archives").glob("*.sr")):
    pkg, bs, mode, limit = file.stem.split("-")
    blob = file.read_bytes()
    data = src[pkg]
    table = rows.pop(file.stem)
    full = set()
    stats["archives"] += 1
    for name, original in data.items():
        out, seen, (size, codec, num) = extract(blob, name, dense=True)
        assert (
            size == int(bs)
            and codec
            == {
                "raw": 0,
                "zstd": 1,
                "trained": 2,
                "flat": 3,
                "global": 4,
                "local": 4,
                "core": 4,
            }[mode]
            and num == len(data)
        )
        assert out == original
        full.update(*seen.values())
        stats["files"] += 1
        stats["blocks"] += (len(original) + size - 1) // size
    assert len(full) == len(blob)
    for query, policy in itertools.product(
        ["diff", "64B"], ["ranges", "dense"] if codec >= 3 else ["ranges"]
    ):
        visits = {}
        for name, original in data.items():
            m = meta[pkg][name]
            s = m["start"]
            e = m["end"] if query == "diff" else min(s + 64, len(original))
            out, seen, _ = extract(blob, name, s, e, policy == "dense")
            assert out == original[s:e]
            visits[name] = seen
            stats["slices"] += 1
        for a, b in itertools.permutations(data, 2):
            first, second = visits[a], visits[b]
            cached = set().union(*first.values())
            needed = set().union(*second.values())
            values = dict(
                stored=len(blob),
                cold=len(cached),
                warm=len(needed - cached),
                reused=len(cached & needed),
            )
            for c in cats:
                values["first_" + c] = len(first[c])
                values["second_" + c] = len(second[c] - cached)
            r = table.pop((query, policy, a, b))
            stats["pairs"] += 1
            for k, v in values.items():
                if int(r[k]) != v:
                    issue = mode, policy, k
                    errors[issue] += 1
                    if errors[issue] == 1:
                        print(
                            "disagree",
                            file.stem,
                            query,
                            policy,
                            a,
                            b,
                            k,
                            v,
                            "vs csv",
                            r[k],
                            flush=True,
                        )
    assert not table
assert not rows
print(stats, errors)
assert not errors
