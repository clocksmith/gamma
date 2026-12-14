"""SR03 isolated range decoder with byte accounting, range-request counting (raw and
coalesced contiguous intervals), and support for Codec 6 (composed) and Codec 7 (flat literal
with identical tiered canonical Huffman + token-LZ).
"""

from __future__ import annotations

from collections import Counter
import struct
import zstandard as zstd

FLAG_USE_LZ = 1


def count_coalesced_intervals(ranges: list[tuple[str, int, int, int]], gap: int = 0) -> int:
    """Count distinct byte-range requests after coalescing overlapping/adjacent intervals
    (or intervals separated by <= `gap` bytes, e.g., gap=0 for exact contiguous ranges,
    gap=64 for 64-byte cache-line coalescing)."""
    if not ranges:
        return 0
    intervals = sorted((at, at + n) for _, at, n, charge in ranges if charge > 0 and n > 0)
    if not intervals:
        return 0
    merged = 1
    cur_end = intervals[0][1]
    for lo, hi in intervals[1:]:
        if lo <= cur_end + gap:
            if hi > cur_end:
                cur_end = hi
        else:
            merged += 1
            cur_end = hi
    return merged


class Meter:
    def __init__(self, blob: bytes) -> None:
        self.blob = blob
        self.seen = bytearray(len(blob))
        self.cost: Counter = Counter()
        self.ranges: list[tuple[str, int, int, int]] = []

    def get(self, kind: str, at: int, n: int) -> bytes:
        if at < 0 or n < 0 or at + n > len(self.blob):
            raise ValueError("invalid range")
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

    def coalesced_ranges(self, gap: int = 0) -> int:
        return count_coalesced_intervals(self.ranges, gap=gap)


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


class Reader:
    def __init__(self, blob: bytes, dense: bool = False) -> None:
        self.io = m = Meter(blob)
        magic, self.codec, self.block, n, self.core_size = m.read("directory", 0, "4sBHHI")
        if magic not in (b"SR01", b"SR02", b"SR03") or self.codec > 7 or (self.codec == 5) != (self.block == 0):
            raise ValueError("bad header")
        pos = 13
        self.files: dict[str, tuple[int, int, int]] = {}
        self.dense = dense
        self.banks: dict[int, tuple[int, int, int, str]] = {}
        self.memo: dict[tuple[int, int], bytes] = {}
        self.huff_meta: tuple | None = None
        for _ in range(n):
            (length,) = m.read("directory", pos, "H")
            path = m.get("directory", pos + 2, length).decode()
            pos += 2 + length
            if path in self.files:
                raise ValueError("duplicate path")
            self.files[path] = m.read("directory", pos, "III")
            pos += 12
        self.base = pos

    def bank(self, at: int, length: int, kind: str) -> tuple[int, int, int, str]:
        if not length:
            return (0, 0, at, kind)
        if at not in self.banks:
            if self.dense:
                self.io.get(kind, at, length)
            if self.codec in (6, 7) and kind == "shared":
                a, b, flags, n_bands = self.io.read(kind, at, "HHBB")
                band_raw = self.io.get(kind, at + 6, 2 * n_bands)
                data_pos = at + 6 + 2 * n_bands
                if a + b > 256:
                    raise ValueError("bad sr03 shared bank symbol count")
                if self.codec == 6 and (6 + 2 * n_bands + a + 2 * b) != length:
                    raise ValueError("bad sr03 codec 6 shared bank length")
                if self.codec == 7 and (6 + 2 * n_bands + a + 2 * (b + 1)) > length:
                    raise ValueError("bad sr03 codec 7 shared bank length")
                lengths: list[int] = []
                for i in range(n_bands):
                    cnt = band_raw[2 * i]
                    blen = band_raw[2 * i + 1]
                    if cnt == 0 or not (1 <= blen <= 15):
                        raise ValueError("bad sr03 band entry")
                    lengths.extend([blen] * cnt)
                if len(lengths) > 256:
                    raise ValueError("sr03 band table exceeds 256 symbols")
                decode_tbl, min_l, max_l = build_huff_decode_table(lengths)
                use_lz = bool(flags & FLAG_USE_LZ)
                match_sym = (len(lengths) - 1) if use_lz else -1
                self.huff_meta = (decode_tbl, min_l, max_l, use_lz, match_sym, len(lengths))
                self.banks[at] = (a, b, data_pos, kind)
            else:
                a, b = self.io.read(kind, at, "HH")
                if a + b > 256 or (self.codec in (4, 6) and 4 + a + 2 * b != length):
                    raise ValueError("bad bank")
                self.banks[at] = (a, b, at + 4, kind)
        return self.banks[at]

    def word(self, t: int, shared: tuple[int, int, int, str], local: tuple[int, int, int, str]) -> bytes:
        k = shared[0] + shared[1]
        leaves, rules, pos, kind = shared if t < k else local
        key = (pos, t)
        if key in self.memo:
            return self.memo[key]
        j = t if t < k else t - k
        if j >= leaves + rules:
            raise ValueError("unbound ID")
        if j < leaves:
            result = self.io.get(kind, pos + j, 1)
        else:
            r = j - leaves
            start = pos + leaves + 2 * r
            if self.codec in (3, 7) and kind == "shared":
                lo, hi = self.io.read(kind, start, "HH")
                pool_base = pos + leaves + 2 * (rules + 1)
                if hi <= lo or pool_base + hi > self.base + self.core_size:
                    raise ValueError("bad flat word")
                result = self.io.get(kind, pool_base + lo, hi - lo)
            else:
                a, b = self.io.read(kind, start, "BB")
                if max(a, b) >= t:
                    raise ValueError("cyclic rule")
                result = self.word(a, shared, local) + self.word(b, shared, local)
        if len(result) > self.block:
            raise ValueError("expansion exceeds chunk")
        self.memo[key] = result
        return result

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
        if not self.codec:
            return payload
        if self.codec <= 2:
            d = None
            if self.codec == 2:
                d = zstd.ZstdCompressionDict(self.io.get("shared", self.base, self.core_size))
            return zstd.ZstdDecompressor(dict_data=d).decompress(payload)
        core = self.bank(self.base, self.core_size, "shared")
        local = self.bank(index - extra, extra, "local")
        if self.codec in (6, 7):
            assert self.huff_meta is not None
            decode_tbl, min_l, max_l, use_lz, match_sym, _ = self.huff_meta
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
                        out.extend(self.word(tok, core, local))
                else:
                    tokens.append(sym)
                    out.extend(self.word(sym, core, local))
            br.check_canonical_end()
            return out

        total = sum(core[:2]) + sum(local[:2])
        width = max(1, (total - 1).bit_length())
        stream = int.from_bytes(payload, "little")
        out = bytearray()
        used = 0
        while len(out) < raw:
            used += width
            if used > 8 * len(payload):
                raise ValueError("truncated stream")
            out.extend(self.word(stream & ((1 << width) - 1), core, local))
            stream >>= width
        if stream or len(payload) * 8 - used >= 8:
            raise ValueError("noncanonical padding")
        return out

    def read(self, path: str, start: int, end: int) -> bytes:
        length, extra, index = self.files[path]
        if not 0 <= start < end <= length:
            raise ValueError("invalid request")
        if self.codec == 5:
            return self.io.get("payload", index + start, end - start)
        result = bytearray()
        for i in range(start // self.block, (end - 1) // self.block + 1):
            lo, hi = self.io.read("index", index + 4 * i, "II")
            block_start = i * self.block
            n = min(length - block_start, self.block)
            piece = self.unpack(self.io.get("payload", lo, hi - lo), n, index, extra)
            if len(piece) != n:
                raise ValueError("wrong decoded length")
            result.extend(piece[max(0, start - block_start) : end - block_start])
        return bytes(result)
