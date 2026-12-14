"""SR04 isolated byte-range decoder with symmetric gap-charged transport accounting.

Key guarantees:
  1. Every byte read (header, directory, shared bank, local bank, chunk index, payload)
     passes through Meter.get(). No side tables or uncharged metadata.
  2. Coalescing with gap > 0 charges EVERY bridged inter-range byte between merged spans
     identically to SR04, plain zstd, trained zstd, and direct raw reads:
       wire_bytes(gap)      = sum(hi - lo for lo, hi in merged_intervals(gap))
       gap_bytes(gap)       = wire_bytes(gap) - logical_bytes  (>= 0)
       effective_bytes      = wire_bytes(gap) + req_overhead * requests(gap)
  3. Tracks exact minimum sequential dependency rounds (serial_rounds):
       direct: 2; zstd / trained / SR04-dense: 3; SR04-ranges: 3 + max_dict_chase_depth.
"""

from __future__ import annotations

from collections import Counter
import struct
import zstandard as zstd

MAGIC = b"SR04"
FLAG_USE_LZ = 1


def extract_exact_intervals(seen: bytearray) -> list[tuple[int, int]]:
    """Return sorted disjoint maximal [lo, hi) intervals where seen[i] == 1."""
    intervals: list[tuple[int, int]] = []
    n = len(seen)
    i = 0
    while i < n:
        idx = seen.find(1, i)
        if idx < 0:
            break
        end = seen.find(0, idx)
        if end < 0:
            end = n
        intervals.append((idx, end))
        i = end
    return intervals


def coalesce_intervals(
    intervals: list[tuple[int, int]],
    gap: int = 0,
) -> list[tuple[int, int]]:
    """Coalesce sorted or unsorted [lo, hi) intervals separated by <= gap bytes.
    Returns sorted disjoint merged intervals whose span INCLUDES all bridged gap bytes."""
    clean = sorted((lo, hi) for lo, hi in intervals if hi > lo)
    if not clean:
        return []
    merged: list[tuple[int, int]] = []
    cur_lo, cur_hi = clean[0]
    for lo, hi in clean[1:]:
        if lo <= cur_hi + gap:
            if hi > cur_hi:
                cur_hi = hi
        else:
            merged.append((cur_lo, cur_hi))
            cur_lo, cur_hi = lo, hi
    merged.append((cur_lo, cur_hi))
    return merged


def transport_summary_from_intervals(
    exact_intervals: list[tuple[int, int]],
    *,
    gap: int = 0,
    req_overhead: int = 0,
) -> dict[str, int]:
    """Compute symmetric gap-charged transport stats from deduplicated exact intervals."""
    exact = coalesce_intervals(exact_intervals, gap=0)
    logical_bytes = sum(hi - lo for lo, hi in exact)
    merged = coalesce_intervals(exact, gap=gap)
    wire_bytes = sum(hi - lo for lo, hi in merged)
    gap_bytes = wire_bytes - logical_bytes
    requests = len(merged)
    effective_bytes = wire_bytes + req_overhead * requests
    return {
        "logical_bytes": logical_bytes,
        "gap_bytes": gap_bytes,
        "wire_bytes": wire_bytes,
        "requests": requests,
        "effective_bytes": effective_bytes,
    }


class Meter:
    def __init__(self, blob: bytes) -> None:
        self.blob = blob
        self.seen = bytearray(len(blob))
        self.cost: Counter = Counter()
        self.ranges: list[tuple[str, int, int, int]] = []

    def get(self, kind: str, at: int, n: int) -> bytes:
        if at < 0 or n < 0 or at + n > len(self.blob):
            raise ValueError(f"invalid range [{at}, {at + n}) for blob len {len(self.blob)}")
        if n:
            charge = self.seen.count(0, at, at + n)
            if charge:
                self.cost[kind] += charge
                self.ranges.append((kind, at, n, charge))
                self.seen[at : at + n] = b"\x01" * n
        return self.blob[at : at + n]

    def read(self, kind: str, at: int, fmt: str) -> tuple:
        return struct.unpack("<" + fmt, self.get(kind, at, struct.calcsize("<" + fmt)))

    def raw_range_ops(self) -> int:
        return len(self.ranges)

    def exact_intervals(self) -> list[tuple[int, int]]:
        return extract_exact_intervals(self.seen)

    def transport_metrics(self, *, gap: int = 0, req_overhead: int = 0) -> dict[str, int]:
        return transport_summary_from_intervals(
            self.exact_intervals(), gap=gap, req_overhead=req_overhead
        )


class BitReader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.bitpos = 0
        self.total_bits = len(data) * 8

    def read_bits(self, width: int) -> int:
        if width == 0:
            return 0
        if self.bitpos + width > self.total_bits:
            raise ValueError("truncated bitstream")
        val = 0
        rem = width
        while rem > 0:
            byte_i = self.bitpos >> 3
            bit_off = self.bitpos & 7
            take = min(rem, 8 - bit_off)
            shift = 8 - bit_off - take
            mask = (1 << take) - 1
            val = (val << take) | ((self.data[byte_i] >> shift) & mask)
            self.bitpos += take
            rem -= take
        return val

    def check_canonical_end(self) -> None:
        rem = self.total_bits - self.bitpos
        if rem >= 8:
            raise ValueError("noncanonical trailing bytes")
        if rem > 0 and self.read_bits(rem) != 0:
            raise ValueError("noncanonical nonzero padding")


def build_huff_decode_table(lengths: list[int]) -> tuple[dict[tuple[int, int], int], int, int]:
    active = [(l, s) for s, l in enumerate(lengths) if l > 0]
    if not active:
        raise ValueError("empty Huffman table")
    active.sort()
    max_l = max(l for l, _ in active)
    if sum(1 << (max_l - l) for l, _ in active) > (1 << max_l):
        raise ValueError("invalid Huffman lengths (Kraft > 1)")
    table: dict[tuple[int, int], int] = {}
    code = 0
    prev_len = active[0][0]
    for length, sym in active:
        code <<= length - prev_len
        table[(length, code)] = sym
        code += 1
        prev_len = length
    return table, active[0][0], max_l


def parse_band_header(
    io: Meter,
    kind: str,
    at: int,
    length: int,
    *,
    is_flat: bool,
) -> tuple[int, int, int, tuple]:
    a, b, flags, n_bands = io.read(kind, at, "HHBB")
    band_raw = io.get(kind, at + 6, 2 * n_bands)
    data_pos = at + 6 + 2 * n_bands
    if a + b > 256:
        raise ValueError("bank symbol count exceeds 256")
    if not is_flat and (6 + 2 * n_bands + a + 2 * b) != length:
        raise ValueError("bad composed bank length")
    if is_flat and (6 + 2 * n_bands + a + 2 * (b + 1)) > length:
        raise ValueError("bad flat bank length")
    lengths: list[int] = []
    for i in range(n_bands):
        cnt = band_raw[2 * i]
        blen = band_raw[2 * i + 1]
        if cnt == 0 or not (1 <= blen <= 15):
            raise ValueError("bad band entry")
        lengths.extend([blen] * cnt)
    if len(lengths) > 256:
        raise ValueError("band table exceeds 256 symbols")
    decode_tbl, min_l, max_l = build_huff_decode_table(lengths)
    use_lz = bool(flags & FLAG_USE_LZ)
    match_sym = (len(lengths) - 1) if use_lz else -1
    huff_meta = (decode_tbl, min_l, max_l, use_lz, match_sym, len(lengths))
    return a, b, data_pos, huff_meta


class Reader:
    def __init__(self, blob: bytes, dense: bool = True) -> None:
        self.io = m = Meter(blob)
        magic, self.codec, self.block, n, self.core_size = m.read("directory", 0, "4sBHHI")
        if magic != MAGIC or self.codec not in (0, 1, 2, 5, 6, 8, 9) or (self.codec == 5) != (self.block == 0):
            raise ValueError(f"bad SR04 header: magic={magic!r} codec={self.codec} block={self.block}")
        pos = 13
        self.files: dict[str, tuple[int, int, int]] = {}
        self.file_order: list[str] = []
        self.dense = dense
        self.banks: dict[int, tuple[int, int, int, str]] = {}
        self.local_huff: dict[int, tuple] = {}
        self.memo: dict[tuple[int, int], bytes] = {}
        self.memo_depth: dict[tuple[int, int], int] = {}
        self.huff_meta: tuple | None = None
        self._zstd_decomp: zstd.ZstdDecompressor | None = None
        self.max_chase_rounds = 0
        self.did_read = False

        for _ in range(n):
            (length,) = m.read("directory", pos, "H")
            path = m.get("directory", pos + 2, length).decode("utf-8")
            pos += 2 + length
            if path in self.files:
                raise ValueError("duplicate path")
            self.files[path] = m.read("directory", pos, "III")
            self.file_order.append(path)
            pos += 12
        self.base = pos

    def serial_rounds(self) -> int:
        """Minimum sequential round trips required by data dependencies."""
        if not self.did_read:
            return 1
        if self.codec == 5:
            return 2
        if self.codec in (0, 1, 2) or self.dense or self.codec == 9:
            return 3
        return 3 + self.max_chase_rounds

    def bank(self, at: int, length: int, kind: str) -> tuple[int, int, int, str]:
        if not length:
            return (0, 0, at, kind)
        if at not in self.banks:
            if self.dense:
                self.io.get(kind, at, length)
            if self.codec in (6, 8) and kind == "shared":
                a, b, data_pos, huff_meta = parse_band_header(
                    self.io, kind, at, length, is_flat=(self.codec == 8)
                )
                self.huff_meta = huff_meta
                self.banks[at] = (a, b, data_pos, kind)
            elif self.codec == 9 and kind == "local":
                a, b, data_pos, huff_meta = parse_band_header(
                    self.io, kind, at, length, is_flat=False
                )
                self.local_huff[at] = huff_meta
                self.banks[at] = (a, b, data_pos, kind)
            else:
                a, b = self.io.read(kind, at, "HH")
                if a + b > 256 or (4 + a + 2 * b != length):
                    raise ValueError("bad local DAG bank")
                self.banks[at] = (a, b, at + 4, kind)
        return self.banks[at]

    def word(
        self,
        t: int,
        shared: tuple[int, int, int, str],
        local: tuple[int, int, int, str],
    ) -> tuple[bytes, int]:
        k = shared[0] + shared[1]
        leaves, rules, pos, kind = shared if t < k else local
        key = (pos, t)
        if key in self.memo:
            return self.memo[key], self.memo_depth[key]
        j = t if t < k else t - k
        if j >= leaves + rules:
            raise ValueError("unbound token ID")
        if j < leaves:
            result = self.io.get(kind, pos + j, 1)
            depth = 1
        else:
            r = j - leaves
            start = pos + leaves + 2 * r
            if self.codec == 8 and kind == "shared":
                lo, hi = self.io.read(kind, start, "HH")
                pool_base = pos + leaves + 2 * (rules + 1)
                if hi <= lo or pool_base + hi > self.base + self.core_size:
                    raise ValueError("bad flat-iso word slice")
                result = self.io.get(kind, pool_base + lo, hi - lo)
                depth = 2
            else:
                a, b = self.io.read(kind, start, "BB")
                if max(a, b) >= t:
                    raise ValueError("cyclic rule")
                wa, da = self.word(a, shared, local)
                wb, db = self.word(b, shared, local)
                result = wa + wb
                depth = 1 + max(da, db)
        if len(result) > self.block:
            raise ValueError("expansion exceeds block size")
        self.memo[key] = result
        self.memo_depth[key] = depth
        if not self.dense and depth > self.max_chase_rounds:
            self.max_chase_rounds = depth
        return result, depth

    def decode_huff_sym(self, br: BitReader, decode_tbl: dict, min_l: int, max_l: int) -> int:
        code = br.read_bits(min_l)
        length = min_l
        while True:
            sym = decode_tbl.get((length, code))
            if sym is not None:
                return sym
            if length >= max_l:
                raise ValueError("invalid Huffman code")
            code = (code << 1) | br.read_bits(1)
            length += 1

    def unpack(self, payload: bytes, raw: int, index: int, extra: int) -> bytearray | bytes:
        if self.codec == 0:
            return payload
        if self.codec in (1, 2):
            if self._zstd_decomp is None:
                d = None
                if self.codec == 2:
                    d = zstd.ZstdCompressionDict(self.io.get("shared", self.base, self.core_size))
                self._zstd_decomp = zstd.ZstdDecompressor(dict_data=d)
            return self._zstd_decomp.decompress(payload)

        if self.codec == 9:
            local_at = index - extra
            core = (0, 0, self.base, "shared")
            local = self.bank(local_at, extra, "local")
            huff_meta = self.local_huff[local_at]
        else:
            core = self.bank(self.base, self.core_size, "shared")
            local = self.bank(index - extra, extra, "local")
            assert self.huff_meta is not None
            huff_meta = self.huff_meta

        decode_tbl, min_l, max_l, use_lz, match_sym, _ = huff_meta
        br = BitReader(payload)
        out = bytearray()
        tokens: list[int] = []
        while len(out) < raw:
            sym = self.decode_huff_sym(br, decode_tbl, min_l, max_l)
            if use_lz and sym == match_sym:
                pos_tok = len(tokens)
                if pos_tok == 0:
                    raise ValueError("LZ match at start of chunk")
                dbits = (pos_tok - 1).bit_length() if pos_tok > 1 else 0
                dist = br.read_bits(dbits) + 1
                if dist > pos_tok:
                    raise ValueError("LZ distance out of bounds")
                length = br.read_bits(4) + 2
                for _ in range(length):
                    tok = tokens[len(tokens) - dist]
                    tokens.append(tok)
                    w, _ = self.word(tok, core, local)
                    out.extend(w)
            else:
                tokens.append(sym)
                w, _ = self.word(sym, core, local)
                out.extend(w)
        br.check_canonical_end()
        return out

    def read(self, path: str, start: int, end: int) -> bytes:
        self.did_read = True
        length, extra, index = self.files[path]
        if not 0 <= start < end <= length:
            raise ValueError(f"invalid request {path}[{start}:{end}] for len={length}")
        if self.codec == 5:
            return self.io.get("payload", index + start, end - start)
        result = bytearray()
        for i in range(start // self.block, (end - 1) // self.block + 1):
            lo, hi = self.io.read("index", index + 4 * i, "II")
            block_start = i * self.block
            n = min(length - block_start, self.block)
            piece = self.unpack(self.io.get("payload", lo, hi - lo), n, index, extra)
            if len(piece) != n:
                raise ValueError(f"wrong decoded length {len(piece)} != {n}")
            result.extend(piece[max(0, start - block_start) : end - block_start])
        return bytes(result)
