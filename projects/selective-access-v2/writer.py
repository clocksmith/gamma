"""Self-contained SR02 archive writer with tiered canonical Huffman + token-LZ over shared-core/local BPE.

Supports all SR01 codecs (0..5) plus:
  - Codec 6 (`sr02-band`): Tiered canonical Huffman over frequency-ordered shared leaves,
    shared core BPE rules, optional pruned per-file local BPE rules, and optional cost-aware
    intra-block token-LZ back-references. All shared/local dictionary definitions remain
    strictly demand-paged by byte range under Meter.
"""

from __future__ import annotations

from collections import Counter
from struct import pack
import zstandard as zstd

FLAG_USE_LZ = 1


def canonical_codes(lengths: list[int]) -> dict[int, tuple[int, int]]:
    """Build canonical Huffman (code_int, bit_len) map from per-symbol bit lengths (0 = unused)."""
    active = [(l, s) for s, l in enumerate(lengths) if l > 0]
    if not active:
        return {}
    active.sort()
    codes: dict[int, tuple[int, int]] = {}
    code = 0
    prev_len = active[0][0]
    for length, sym in active:
        code <<= length - prev_len
        codes[sym] = (code, length)
        code += 1
        prev_len = length
    # Verify exact Kraft sum <= 1
    max_l = max(l for l, _ in active)
    if sum(1 << (max_l - l) for l, _ in active) > (1 << max_l):
        raise ValueError("invalid Huffman lengths (Kraft > 1)")
    return codes


def build_band_table(
    sym_freqs: Counter,
    n_leaves: int,
    n_rules: int,
    max_local: int,
    match_sym: int | None,
    leaf_splits: tuple[int, ...] = (4, 12, 24),
    rule_splits: tuple[int, ...] = (16, 48),
) -> tuple[list[tuple[int, int]], list[int]]:
    """Construct compact contiguous (count, bit_len) bands satisfying Kraft <= 1.

    Returns (bands, lengths_per_symbol). Each band covers `count` consecutive IDs
    with uniform bit length `bit_len` in 1..15. Total encoded table size is
    only `2 * len(bands)` bytes (typically 14-18 bytes).
    """
    prefix = n_leaves + n_rules
    segs: list[tuple[int, int]] = []

    cur = 0
    for sz in leaf_splits:
        if cur >= n_leaves:
            break
        take = min(sz, n_leaves - cur)
        segs.append((cur, cur + take))
        cur += take
    if cur < n_leaves:
        segs.append((cur, n_leaves))

    cur = n_leaves
    for sz in rule_splits:
        if cur >= prefix:
            break
        take = min(sz, prefix - cur)
        segs.append((cur, cur + take))
        cur += take
    if cur < prefix:
        segs.append((cur, prefix))

    if max_local > 0:
        segs.append((prefix, prefix + max_local))
    if match_sym is not None:
        segs.append((match_sym, match_sym + 1))

    seg_info = []
    for lo, hi in segs:
        S = hi - lo
        F = sum(sym_freqs.get(i, 0) for i in range(lo, hi))
        seg_info.append((lo, hi, S, max(F, 1)))

    MAXL = 15
    BUDGET = 1 << MAXL
    Ls = [MAXL] * len(seg_info)
    used = sum(s[2] for s in seg_info)
    if used > BUDGET:
        raise ValueError("too many symbols for MAXL=15")

    while True:
        best_i = -1
        best_ratio = -1.0
        for idx, (_, _, S, F) in enumerate(seg_info):
            if Ls[idx] <= 1:
                continue
            add = S * (1 << (MAXL - Ls[idx]))
            if used + add <= BUDGET:
                ratio = F / add
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_i = idx
        if best_i < 0:
            break
        used += seg_info[best_i][2] * (1 << (MAXL - Ls[best_i]))
        Ls[best_i] -= 1

    # Merge adjacent bands with identical bit_len to shrink header further
    bands: list[tuple[int, int]] = []
    for (_, _, S, _), L in zip(seg_info, Ls):
        if bands and bands[-1][1] == L and bands[-1][0] + S <= 255:
            bands[-1] = (bands[-1][0] + S, L)
        else:
            rem = S
            while rem > 0:
                take = min(rem, 255)
                bands.append((take, L))
                rem -= take

    n_sym = sum(c for c, _ in bands)
    lengths = [0] * n_sym
    pos = 0
    for c, L in bands:
        for i in range(pos, pos + c):
            lengths[i] = L
        pos += c
    return bands, lengths


class BitWriter:
    """Canonical MSB-first bit packer with zero-bit padding to a byte boundary."""

    def __init__(self) -> None:
        self.buf = bytearray()
        self.acc = 0
        self.nbits = 0

    def write(self, val: int, width: int) -> None:
        if width == 0:
            return
        if not (0 <= val < (1 << width)):
            raise ValueError(f"bit value {val} out of range for width {width}")
        self.acc = (self.acc << width) | val
        self.nbits += width
        while self.nbits >= 8:
            self.nbits -= 8
            self.buf.append((self.acc >> self.nbits) & 0xFF)
            self.acc &= (1 << self.nbits) - 1

    def finish(self) -> bytes:
        if self.nbits > 0:
            self.buf.append((self.acc << (8 - self.nbits)) & 0xFF)
            self.acc = 0
            self.nbits = 0
        return bytes(self.buf)


def apply_pair(rows: list[list[list[int]]], pair: tuple[int, int], token: int) -> None:
    a, b = pair
    for chunks in rows:
        for j, seq in enumerate(chunks):
            if a not in seq or b not in seq:
                continue
            i = 0
            new: list[int] = []
            n = len(seq)
            while i < n:
                if seq[i] == a and i + 1 < n and seq[i + 1] == b:
                    new.append(token)
                    i += 2
                else:
                    new.append(seq[i])
                    i += 1
            chunks[j] = new


def train_bpe(
    rows: list[list[list[int]]],
    start: int,
    count: int,
    *,
    shared: bool = False,
    min_freq: int = 3,
) -> list[tuple[int, int]]:
    rules: list[tuple[int, int]] = []
    for i in range(count):
        hist: Counter = Counter()
        support: Counter = Counter()
        for chunks in rows:
            h = Counter(p for seq in chunks for p in zip(seq, seq[1:]) if min(p) >= 0)
            hist.update(h)
            if shared:
                support.update(h.keys())
        pair = min(
            (p for p in hist if hist[p] >= min_freq and (not shared or support[p] >= 2)),
            key=lambda p: (-hist[p], p),
            default=None,
        )
        if pair is None:
            break
        rules.append(pair)
        apply_pair(rows, pair, start + i)
    return rules


def pack_bank(chars: list[int], rules: list[tuple[int, int]], flat: bool = False) -> bytes:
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


def pack_fixed_bits(seq: list[int], width: int) -> bytes:
    value = 0
    for t in reversed(seq):
        if not 0 <= t < (1 << width):
            raise ValueError(t)
        value = (value << width) | t
    return value.to_bytes((len(seq) * width + 7) // 8, "little")


def lz_compress_tokens(seq: list[int], lengths: list[int], match_sym: int) -> list[tuple]:
    """Cost-aware intra-chunk LZ77 over token IDs (allows overlapping matches)."""
    out: list[tuple] = []
    i = 0
    n = len(seq)
    m_bits = lengths[match_sym]
    while i < n:
        best_save = 0
        best_op = None
        if i > 0:
            dbits = (i - 1).bit_length() if i > 1 else 0
            max_l = min(17, n - i)
            for d in range(1, i + 1):
                l = 0
                lit_bits = 0
                while l < max_l and seq[i - d + l] == seq[i + l]:
                    lit_bits += lengths[seq[i + l]]
                    l += 1
                    if l >= 2:
                        cost = m_bits + dbits + 4
                        save = lit_bits - cost
                        if save > best_save:
                            best_save = save
                            best_op = ("M", d, l)
        if best_op is not None:
            out.append(best_op)
            i += best_op[2]
        else:
            out.append(("L", seq[i]))
            i += 1
    return out


def encode_sr02_band(
    files: dict[str, bytes],
    split: list[list[bytes]],
    *,
    core_cap: int = 144,
    local_cap: int = 16,
    local_min_freq: int = 8,
    use_lz: bool = True,
    limit: int = 256,
) -> tuple[bytes, list[tuple[bytes, list[bytes]]]]:
    alphabet = [set(d) for d in files.values()]
    byte_freq = Counter(b for d in files.values() for b in d)
    common_set = {k for k, v in Counter(x for s in alphabet for x in s).items() if v >= 2}
    # Sort shared byte leaves by descending corpus frequency (0 extra bytes!)
    common = sorted(common_set, key=lambda b: (-byte_freq[b], b))
    local_chars = [sorted(s.difference(common_set)) for s in alphabet]
    reserve = 1 if use_lz else 0
    room = (limit - reserve) - len(common) - max(map(len, local_chars))
    if room < 0:
        raise ValueError("alphabet exceeds ID budget")

    ids = {b: i for i, b in enumerate(common)}
    rows = [[[ids.get(b, -1 - b) for b in chunk] for chunk in chunks] for chunks in split]
    core_rules = train_bpe(rows, len(common), min(core_cap, room), shared=True, min_freq=3)
    prefix = len(common) + len(core_rules)

    file_chunks: list[list[list[int]]] = []
    file_local_rules: list[list[tuple[int, int]]] = []
    for chars, chunks in zip(local_chars, rows):
        table = {-1 - c: i + prefix for i, c in enumerate(chars)}
        chunks = [[table.get(t, t) for t in seq] for seq in chunks]
        start = prefix + len(chars)
        max_more = min(local_cap, (limit - reserve) - start)
        more = train_bpe([chunks], start, max_more, shared=False, min_freq=local_min_freq) if max_more > 0 else []
        file_chunks.append(chunks)
        file_local_rules.append(more)

    max_local = max(len(c) + len(r) for c, r in zip(local_chars, file_local_rules))
    max_id = prefix + max_local
    match_sym = max_id if use_lz else None
    n_sym = max_id + (1 if use_lz else 0)
    if n_sym > 256:
        raise ValueError(f"symbol count {n_sym} exceeds 256")

    # Two-pass refinement of token-LZ decisions and tiered canonical Huffman lengths
    lengths = [8] * n_sym
    if match_sym is not None:
        lengths[match_sym] = 5
    bands: list[tuple[int, int]] = []
    streams: list[list[list[tuple]]] = []
    for _ in range(2):
        sym_freqs: Counter = Counter()
        streams = []
        for chunks in file_chunks:
            fst: list[list[tuple]] = []
            for seq in chunks:
                if use_lz:
                    ops = lz_compress_tokens(seq, lengths, match_sym)
                    for op in ops:
                        sym_freqs[op[1] if op[0] == "L" else match_sym] += 1
                    fst.append(ops)
                else:
                    for t in seq:
                        sym_freqs[t] += 1
                    fst.append([("L", t) for t in seq])
            streams.append(fst)
        bands, lengths = build_band_table(sym_freqs, len(common), len(core_rules), max_local, match_sym)

    codes = canonical_codes(lengths)
    flags = FLAG_USE_LZ if use_lz else 0
    band_bytes = bytes(x for c, l in bands for x in (c, l))
    shared_bank = (
        pack("<HHBB", len(common), len(core_rules), flags, len(bands))
        + band_bytes
        + bytes(common)
        + bytes(i for pair in core_rules for i in pair)
    )

    outputs: list[tuple[bytes, list[bytes]]] = []
    for chars, more, fst in zip(local_chars, file_local_rules, streams):
        extension = pack_bank(chars, more) if (chars or more) else b""
        encoded_chunks: list[bytes] = []
        for ops in fst:
            bw = BitWriter()
            pos_tok = 0
            for op in ops:
                if op[0] == "L":
                    code, bit_len = codes[op[1]]
                    bw.write(code, bit_len)
                    pos_tok += 1
                else:
                    _, dist, length = op
                    code, bit_len = codes[match_sym]
                    bw.write(code, bit_len)
                    dbits = (pos_tok - 1).bit_length() if pos_tok > 1 else 0
                    bw.write(dist - 1, dbits)
                    bw.write(length - 2, 4)
                    pos_tok += length
            encoded_chunks.append(bw.finish())
        outputs.append((extension, encoded_chunks))
    return shared_bank, outputs


def encode_sr01_vocab(files: dict[str, bytes], split: list[list[bytes]], kind: str, limit: int):
    alphabet = [set(data) for data in files.values()]
    if kind == "local":
        common = []
    elif kind == "core":
        common = sorted(k for k, v in Counter(x for s in alphabet for x in s).items() if v >= 2)
    else:
        common = sorted(set.union(*alphabet))
    local = [sorted(s.difference(common)) for s in alphabet]
    room = limit - len(common) - max(map(len, local))
    if room < 0:
        raise ValueError("alphabet exceeds ID budget")
    ids = {b: i for i, b in enumerate(common)}
    rows = [[[ids.get(b, -1 - b) for b in chunk] for chunk in chunks] for chunks in split]
    count = {"local": 0, "core": min(32, room)}.get(kind, room)
    rules = train_bpe(rows, len(common), count, shared=(kind == "core"), min_freq=3)
    prefix = len(common) + len(rules)
    shared = pack_bank(common, rules, kind == "flat") if prefix else b""
    outputs = []
    for chars, chunks in zip(local, rows):
        table = {-1 - c: i + prefix for i, c in enumerate(chars)}
        chunks = [[table.get(t, t) for t in seq] for seq in chunks]
        start = prefix + len(chars)
        extension = b""
        more = []
        if kind in ("core", "local"):
            more = train_bpe([chunks], start, limit - start, shared=False, min_freq=3)
            extension = pack_bank(chars, more)
        width = max(1, (start + len(more) - 1).bit_length())
        outputs.append((extension, [pack_fixed_bits(seq, width) for seq in chunks]))
    return shared, outputs


def encode(files: dict[str, bytes], size: int, kind: str, limit: int = 256, **kwargs) -> bytes:
    """Encode an archive under SR02 (fully compatible with SR01 codecs 0..5 plus SR02 codec 6)."""
    if kind == "direct":
        header = pack("<4sBHHI", b"SR02", 5, 0, len(files), 0)
        start = len(header) + sum(14 + len(name.encode()) for name in files)
        directory = bytearray()
        bodies = bytearray()
        for name, data in files.items():
            path = name.encode()
            directory.extend(pack("<H", len(path)) + path + pack("<III", len(data), 0, start + len(bodies)))
            bodies.extend(data)
        return header + directory + bodies

    split = [[x[i : i + size] for i in range(0, len(x), size)] for x in files.values()]
    shared = b""
    if kind in ("raw", "zstd") or kind.startswith("trained"):
        dictionary = None
        if kind.startswith("trained"):
            dict_size = int(kind.split("-")[1]) if "-" in kind else 1024
            samples = [x[i : i + 256] for x in files.values() for i in range(0, len(x), 256)]
            dictionary = zstd.train_dictionary(dict_size, samples, threads=0)
            shared = dictionary.as_bytes()
        comp = zstd.ZstdCompressor(level=19, dict_data=dictionary)
        outputs = [(b"", chunks if kind == "raw" else list(map(comp.compress, chunks))) for chunks in split]
        codec = 0 if kind == "raw" else (1 if kind == "zstd" else 2)
    elif kind == "sr02-core-local":
        shared, outputs = encode_sr02_band(
            files, split,
            core_cap=kwargs.get("core_cap", 144),
            local_cap=kwargs.get("local_cap", 16),
            local_min_freq=kwargs.get("local_min_freq", 8),
            use_lz=kwargs.get("use_lz", True),
            limit=limit,
        )
        codec = 6
    elif kind == "sr02-core":
        shared, outputs = encode_sr02_band(
            files, split,
            core_cap=kwargs.get("core_cap", 160),
            local_cap=0,
            local_min_freq=8,
            use_lz=kwargs.get("use_lz", True),
            limit=limit,
        )
        codec = 6
    elif kind == "sr02-core-local-nolz":
        shared, outputs = encode_sr02_band(
            files, split,
            core_cap=kwargs.get("core_cap", 144),
            local_cap=kwargs.get("local_cap", 16),
            local_min_freq=kwargs.get("local_min_freq", 8),
            use_lz=False,
            limit=limit,
        )
        codec = 6
    else:
        shared, outputs = encode_sr01_vocab(files, split, kind, limit)
        codec = 3 if kind == "flat" else 4

    header = pack("<4sBHHI", b"SR02", codec, size, len(files), len(shared))
    start = len(header) + sum(14 + len(name.encode()) for name in files) + len(shared)
    directory = bytearray()
    bodies = bytearray()
    for (name, data), (extra, chunks) in zip(files.items(), outputs):
        path = name.encode()
        index = start + len(bodies) + len(extra)
        directory.extend(pack("<H", len(path)) + path + pack("<III", len(data), len(extra), index))
        offsets = [index + 4 * (len(chunks) + 1)]
        for c in chunks:
            offsets.append(offsets[-1] + len(c))
        bodies.extend(extra + pack(f"<{len(offsets)}I", *offsets) + b"".join(chunks))
    return header + directory + shared + bodies
