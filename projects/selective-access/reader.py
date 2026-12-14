"""SR01 range decoder. Every read, including metadata, goes through Meter."""

import struct
from collections import Counter
import zstandard as zstd


class Meter:
    def __init__(self, blob):
        self.blob = blob
        self.seen = bytearray(len(blob))
        self.cost = Counter()
        self.ranges = []

    def get(self, kind, at, n):
        if at < 0 or n < 0 or at + n > len(self.blob):
            raise ValueError("invalid range")
        if n:
            charge = self.seen.count(0, at, at + n)
            if charge:
                self.cost[kind] += charge
                self.ranges.append((kind, at, n, charge))
                self.seen[at : at + n] = b"\x01" * n
        return self.blob[at : at + n]

    def read(self, kind, at, fmt):
        return struct.unpack("<" + fmt, self.get(kind, at, struct.calcsize("<" + fmt)))


class Reader:
    def __init__(self, blob, dense=False):
        self.io = m = Meter(blob)
        magic, self.codec, self.block, n, self.core_size = m.read(
            "directory", 0, "4sBHHI"
        )
        if magic != b"SR01" or self.codec > 5 or (self.codec == 5) != (self.block == 0):
            raise ValueError("bad header")
        pos = 13
        self.files = {}
        self.dense = dense
        self.banks = {}
        self.memo = {}
        for _ in range(n):
            (length,) = m.read("directory", pos, "H")
            path = m.get("directory", pos + 2, length).decode()
            pos += 2 + length
            if path in self.files:
                raise ValueError("duplicate path")
            self.files[path] = m.read("directory", pos, "III")
            pos += 12
        self.base = pos

    def bank(self, at, length, kind):
        if not length:
            return (0, 0, at, kind)
        if at not in self.banks:
            if self.dense:
                self.io.get(kind, at, length)
            a, b = self.io.read(kind, at, "HH")
            if a + b > 256 or (self.codec == 4 and 4 + a + 2 * b != length):
                raise ValueError("bad bank")
            self.banks[at] = (a, b, at + 4, kind)
        return self.banks[at]

    def word(self, t, shared, local):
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
            if self.codec == 3:
                lo, hi = self.io.read(kind, start, "HH")
                if hi <= lo:
                    raise ValueError("bad word")
                result = self.io.get(kind, pos + leaves + 2 * (rules + 1) + lo, hi - lo)
            else:
                a, b = self.io.read(kind, start, "BB")
                if max(a, b) >= t:
                    raise ValueError("cyclic rule")
                result = self.word(a, shared, local) + self.word(b, shared, local)
        if len(result) > self.block:
            raise ValueError("expansion exceeds chunk")
        self.memo[key] = result
        return result

    def unpack(self, payload, raw, index, extra):
        if not self.codec:
            return payload
        if self.codec <= 2:
            d = None
            if self.codec == 2:
                d = zstd.ZstdCompressionDict(
                    self.io.get("shared", self.base, self.core_size)
                )
            return zstd.ZstdDecompressor(dict_data=d).decompress(payload)
        core = self.bank(self.base, self.core_size, "shared")
        local = self.bank(index - extra, extra, "local")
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

    def read(self, path, start, end):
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
