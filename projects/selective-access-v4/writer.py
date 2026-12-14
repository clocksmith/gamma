"""SR04 archive writer: pure layout isolation between composed BPE-DAG (Codec 6) and
flat literal pool (Codec 8) over the EXACT same vocabulary, Huffman band table, and
byte-identical chunk token-LZ streams, plus per-file dictionary-only control (Codec 9)
and plain/trained zstd -19 baselines across comparable archive sizes.

Wire format (magic b"SR04"):
  Header: <4sBHHI  magic("SR04"), codec, block_size, n_files, core_size
  Directory: n_files entries of <H path_len, path_utf8, <III (raw_len, extra_len, index_off)
  Shared bank: core_size bytes immediately following directory
  Per-file body: extra_len bytes (local bank) + (n_chunks+1)*4B u32 offsets + chunk payloads

Codecs:
  0: raw uncompressed chunks
  1: plain block-indexed zstd -19
  2: trained-dictionary block-indexed zstd -19 (shared bank = raw zstd dict)
  5: direct uncompressed contiguous files (block_size = 0)
  6: composed shared BPE-DAG (+ optional pruned local DAG) + tiered canonical Huffman + token-LZ
  8: flat-iso shared literal pool (+ identical optional local DAG) + IDENTICAL Huffman + chunks
  9: per-file local-only BPE-DAG + per-file tiered canonical Huffman + token-LZ (core_size = 0)
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from struct import pack
import zstandard as zstd

MAGIC = b"SR04"
FLAG_USE_LZ = 1


@dataclass(frozen=True)
class SharedPlan:
    """Frozen vocabulary + encoded chunk streams shared identically by Codec 6 and Codec 8."""

    block_size: int
    common: list[int]
    core_rules: list[tuple[int, int]]
    flags: int
    bands: list[tuple[int, int]]
    outputs: list[tuple[bytes, list[bytes]]]


def canonical_codes(lengths: list[int]) -> dict[int, tuple[int, int]]:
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


def pack_local_dag_bank(chars: list[int], rules: list[tuple[int, int]]) -> bytes:
    return pack("<HH", len(chars), len(rules)) + bytes(chars) + bytes(i for pair in rules for i in pair)


def lz_compress_tokens(seq: list[int], lengths: list[int], match_sym: int) -> list[tuple]:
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


def _encode_chunk_ops(ops: list[tuple], codes: dict[int, tuple[int, int]], match_sym: int | None) -> bytes:
    bw = BitWriter()
    pos_tok = 0
    for op in ops:
        if op[0] == "L":
            code, bit_len = codes[op[1]]
            bw.write(code, bit_len)
            pos_tok += 1
        else:
            assert match_sym is not None
            _, dist, length = op
            code, bit_len = codes[match_sym]
            bw.write(code, bit_len)
            dbits = (pos_tok - 1).bit_length() if pos_tok > 1 else 0
            bw.write(dist - 1, dbits)
            bw.write(length - 2, 4)
            pos_tok += length
    return bw.finish()


def train_shared_plan(
    files: dict[str, bytes],
    *,
    block_size: int = 256,
    core_cap: int = 160,
    local_cap: int = 0,
    local_min_freq: int = 8,
    use_lz: bool = True,
    limit: int = 256,
) -> SharedPlan:
    """Train ONE deterministic shared vocabulary, Huffman table, and encoded chunk streams.
    Codec 6 (composed DAG) and Codec 8 (flat literal pool) serialize this EXACT plan,
    guaranteeing pure layout isolation with bit-identical chunk payloads."""
    split = [[x[i : i + block_size] for i in range(0, len(x), block_size)] for x in files.values()]
    alphabet = [set(d) for d in files.values()]
    byte_freq = Counter(b for d in files.values() for b in d)
    file_support = Counter(x for s in alphabet for x in s)

    common_set = {k for k, v in file_support.items() if v >= 2}
    if not common_set and alphabet:
        common_set = set.union(*alphabet)
    reserve = 1 if use_lz else 0
    # Deterministic safeguard if one file carries many unique rare bytes: promote them to common
    while True:
        local_chars = [sorted(s.difference(common_set)) for s in alphabet]
        max_loc_chars = max(map(len, local_chars)) if local_chars else 0
        room = (limit - reserve) - len(common_set) - max_loc_chars
        if room >= 0:
            break
        # Find the file with max_loc_chars and promote its highest-frequency local byte
        worst_idx = max(range(len(local_chars)), key=lambda i: (len(local_chars[i]), i))
        cand_b = max(local_chars[worst_idx], key=lambda b: (byte_freq[b], -b))
        common_set.add(cand_b)
        if len(common_set) > limit - reserve:
            raise ValueError("union alphabet exceeds 255-symbol ID budget")

    common = sorted(common_set, key=lambda b: (-byte_freq[b], b))
    local_chars = [sorted(s.difference(common_set)) for s in alphabet]
    room = (limit - reserve) - len(common) - (max(map(len, local_chars)) if local_chars else 0)

    ids = {b: i for i, b in enumerate(common)}
    rows = [[[ids.get(b, -1 - b) for b in chunk] for chunk in chunks] for chunks in split]
    core_rules = train_bpe(rows, len(common), min(core_cap, room), shared=(len(files) >= 2), min_freq=3)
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

    max_local = max((len(c) + len(r) for c, r in zip(local_chars, file_local_rules)), default=0)
    max_id = prefix + max_local
    match_sym = max_id if use_lz else None
    n_sym = max_id + (1 if use_lz else 0)
    if n_sym > limit:
        raise ValueError(f"symbol count {n_sym} exceeds {limit}")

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
                    assert match_sym is not None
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
    outputs: list[tuple[bytes, list[bytes]]] = []
    for chars, more, fst in zip(local_chars, file_local_rules, streams):
        extension = pack_local_dag_bank(chars, more) if (chars or more) else b""
        encoded_chunks = [_encode_chunk_ops(ops, codes, match_sym) for ops in fst]
        outputs.append((extension, encoded_chunks))

    return SharedPlan(
        block_size=block_size,
        common=common,
        core_rules=core_rules,
        flags=flags,
        bands=bands,
        outputs=outputs,
    )


def pack_container(
    files: dict[str, bytes],
    codec: int,
    block_size: int,
    shared: bytes,
    outputs: list[tuple[bytes, list[bytes]]],
) -> bytes:
    header = pack("<4sBHHI", MAGIC, codec, block_size, len(files), len(shared))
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


def serialize_shared_plan(files: dict[str, bytes], plan: SharedPlan, *, flat_shared: bool) -> bytes:
    """Serialize a SharedPlan as Codec 6 (composed DAG) or Codec 8 (flat literal pool)
    with byte-for-byte identical local banks and chunk payloads."""
    band_bytes = bytes(x for c, l in plan.bands for x in (c, l))
    hdr = pack("<HHBB", len(plan.common), len(plan.core_rules), plan.flags, len(plan.bands)) + band_bytes
    if not flat_shared:
        shared_bank = hdr + bytes(plan.common) + bytes(i for pair in plan.core_rules for i in pair)
        codec = 6
    else:
        words = [bytes([b]) for b in plan.common]
        for a, b in plan.core_rules:
            words.append(words[a] + words[b])
        pool = bytearray()
        offsets = [0]
        for w in words[len(plan.common) :]:
            pool.extend(w)
            offsets.append(len(pool))
        if len(pool) > 65535:
            raise ValueError("flat literal pool exceeds u16 offset range")
        shared_bank = hdr + bytes(plan.common) + pack(f"<{len(offsets)}H", *offsets) + bytes(pool)
        codec = 8
    return pack_container(files, codec, plan.block_size, shared_bank, plan.outputs)


def encode_local_only(
    files: dict[str, bytes],
    *,
    block_size: int = 256,
    rule_cap: int = 160,
    min_freq: int = 3,
    use_lz: bool = True,
    limit: int = 256,
) -> bytes:
    """Codec 9: per-file self-contained BPE-DAG + tiered canonical Huffman + token-LZ (zero shared bank)."""
    reserve = 1 if use_lz else 0
    outputs: list[tuple[bytes, list[bytes]]] = []
    for data in files.values():
        chunks_raw = [data[i : i + block_size] for i in range(0, len(data), block_size)]
        bfreq = Counter(data)
        leaves = sorted(bfreq.keys(), key=lambda b: (-bfreq[b], b))
        room = (limit - reserve) - len(leaves)
        if room < 0:
            raise ValueError("file alphabet exceeds 255-symbol budget")
        ids = {b: i for i, b in enumerate(leaves)}
        rows = [[[ids[b] for b in ch] for ch in chunks_raw]]
        rules = train_bpe(rows, len(leaves), min(rule_cap, room), shared=False, min_freq=min_freq)
        f_chunks = rows[0]
        prefix = len(leaves) + len(rules)
        match_sym = prefix if use_lz else None
        n_sym = prefix + (1 if use_lz else 0)

        lengths = [8] * n_sym
        if match_sym is not None:
            lengths[match_sym] = 5
        bands: list[tuple[int, int]] = []
        fst: list[list[tuple]] = []
        for _ in range(2):
            sym_freqs: Counter = Counter()
            fst = []
            for seq in f_chunks:
                if use_lz:
                    assert match_sym is not None
                    ops = lz_compress_tokens(seq, lengths, match_sym)
                    for op in ops:
                        sym_freqs[op[1] if op[0] == "L" else match_sym] += 1
                    fst.append(ops)
                else:
                    for t in seq:
                        sym_freqs[t] += 1
                    fst.append([("L", t) for t in seq])
            bands, lengths = build_band_table(sym_freqs, len(leaves), len(rules), 0, match_sym)

        codes = canonical_codes(lengths)
        flags = FLAG_USE_LZ if use_lz else 0
        band_bytes = bytes(x for c, l in bands for x in (c, l))
        local_bank = (
            pack("<HHBB", len(leaves), len(rules), flags, len(bands))
            + band_bytes
            + bytes(leaves)
            + bytes(i for pair in rules for i in pair)
        )
        encoded_chunks = [_encode_chunk_ops(ops, codes, match_sym) for ops in fst]
        outputs.append((local_bank, encoded_chunks))
    return pack_container(files, 9, block_size, b"", outputs)


def encode(files: dict[str, bytes], size: int, kind: str, limit: int = 256) -> bytes:
    if kind == "direct":
        header = pack("<4sBHHI", MAGIC, 5, 0, len(files), 0)
        start = len(header) + sum(14 + len(name.encode()) for name in files)
        directory = bytearray()
        bodies = bytearray()
        for name, data in files.items():
            path = name.encode()
            directory.extend(pack("<H", len(path)) + path + pack("<III", len(data), 0, start + len(bodies)))
            bodies.extend(data)
        return header + directory + bodies

    if kind in ("raw", "zstd") or kind.startswith("trained"):
        split = [[x[i : i + size] for i in range(0, len(x), size)] for x in files.values()]
        shared = b""
        dictionary = None
        if kind.startswith("trained"):
            dict_size = int(kind.split("-")[1]) if "-" in kind else 1024
            samples = [x[i : i + 256] for x in files.values() for i in range(0, len(x), 256)]
            dictionary = zstd.train_dictionary(dict_size, samples, threads=0)
            shared = dictionary.as_bytes()
        comp = zstd.ZstdCompressor(level=19, dict_data=dictionary)
        outputs = [(b"", chunks if kind == "raw" else list(map(comp.compress, chunks))) for chunks in split]
        codec = 0 if kind == "raw" else (1 if kind == "zstd" else 2)
        return pack_container(files, codec, size, shared, outputs)

    if kind == "sr04-core":
        plan = train_shared_plan(files, block_size=size, core_cap=160, local_cap=0, use_lz=True, limit=limit)
        return serialize_shared_plan(files, plan, flat_shared=False)

    if kind == "sr04-flat-iso":
        plan = train_shared_plan(files, block_size=size, core_cap=160, local_cap=0, use_lz=True, limit=limit)
        return serialize_shared_plan(files, plan, flat_shared=True)

    if kind == "sr04-core-local":
        plan = train_shared_plan(
            files, block_size=size, core_cap=144, local_cap=16, local_min_freq=8, use_lz=True, limit=limit
        )
        return serialize_shared_plan(files, plan, flat_shared=False)

    if kind == "sr04-flat-iso-local":
        plan = train_shared_plan(
            files, block_size=size, core_cap=144, local_cap=16, local_min_freq=8, use_lz=True, limit=limit
        )
        return serialize_shared_plan(files, plan, flat_shared=True)

    if kind == "sr04-local-only":
        return encode_local_only(files, block_size=size, rule_cap=160, min_freq=3, use_lz=True, limit=limit)

    raise ValueError(f"unknown SR04 archive kind: {kind}")


def encode_isolated_pair(
    files: dict[str, bytes],
    *,
    block_size: int = 256,
    core_cap: int = 160,
    local_cap: int = 0,
    local_min_freq: int = 8,
    limit: int = 256,
) -> tuple[bytes, bytes]:
    """Build (composed_codec6, flat_iso_codec8) from the single identical SharedPlan."""
    plan = train_shared_plan(
        files,
        block_size=block_size,
        core_cap=core_cap,
        local_cap=local_cap,
        local_min_freq=local_min_freq,
        use_lz=True,
        limit=limit,
    )
    return (
        serialize_shared_plan(files, plan, flat_shared=False),
        serialize_shared_plan(files, plan, flat_shared=True),
    )
