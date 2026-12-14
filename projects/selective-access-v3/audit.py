"""Independent SR03 archive verifier and byte/range-request ledger auditor.

Shares ZERO implementation code with writer.py, reader.py, or predict.py. Parses the
raw SR03 binary wire format (Codecs 0..7, including Codec 6 composed and Codec 7 flat
literal with tiered canonical Huffman + token-LZ) from scratch, and independently
verifies:
  1. 100% of archive SHA-256s, whole-file reconstructions, and dense byte accounting.
  2. Codec 7 flat-pool offset monotonicity and exact pool-length closure.
  3. 100% of recorded multi-read ledgers (exact bytes, raw range ops, gap=0 and gap=64
     coalesced range-request counts, across both demand-paged ranges and dense modes).
  4. 100% of disjoint later-hunk reads across all recorded arms.
"""

from __future__ import annotations

import csv
import hashlib
import json
import struct
import sys
from pathlib import Path
import zstandard as zstd


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class IndependentMeter:
    def __init__(self, raw: bytes) -> None:
        self.raw = raw
        self.mark = bytearray(len(raw))
        self.total = 0
        self.spans: list[tuple[int, int]] = []

    def take(self, offset: int, size: int) -> bytes:
        if offset < 0 or size < 0 or offset + size > len(self.raw):
            raise ValueError(f"range out of bounds: {offset}+{size} > {len(self.raw)}")
        charged = 0
        for idx in range(offset, offset + size):
            if self.mark[idx] == 0:
                self.mark[idx] = 1
                charged += 1
        if charged > 0:
            self.total += charged
            self.spans.append((offset, offset + size))
        return self.raw[offset : offset + size]

    def raw_ops(self) -> int:
        return len(self.spans)

    def coalesced(self, gap: int = 0) -> int:
        if not self.spans:
            return 0
        ordered = sorted(self.spans)
        count = 1
        end = ordered[0][1]
        for lo, hi in ordered[1:]:
            if lo <= end + gap:
                if hi > end:
                    end = hi
            else:
                count += 1
                end = hi
        return count


class IndependentSR03:
    """From-scratch SR03 binary decoder (Codecs 0..7)."""

    def __init__(self, raw: bytes, dense: bool = False) -> None:
        self.m = IndependentMeter(raw)
        self.dense = dense
        hdr = self.m.take(0, 13)
        magic, self.codec, self.block, n_files, self.shared_len = struct.unpack("<4sBHHI", hdr)
        if magic not in (b"SR01", b"SR02", b"SR03") or self.codec > 7:
            raise ValueError(f"bad SR03 header: {magic!r}, codec={self.codec}")
        if (self.codec == 5) != (self.block == 0):
            raise ValueError("direct codec/block mismatch")
        pos = 13
        self.dir: dict[str, tuple[int, int, int]] = {}
        self.order: list[str] = []
        for _ in range(n_files):
            (plen,) = struct.unpack("<H", self.m.take(pos, 2))
            pos += 2
            name = self.m.take(pos, plen).decode("utf-8")
            pos += plen
            fsize, local_len, idx_pos = struct.unpack("<III", self.m.take(pos, 12))
            pos += 12
            if name in self.dir:
                raise ValueError(f"duplicate file {name}")
            self.dir[name] = (fsize, local_len, idx_pos)
            self.order.append(name)
        self.shared_pos = pos
        self.shared_loaded = False
        self.shared_leaves = 0
        self.shared_rules = 0
        self.shared_data_pos = pos
        self.use_lz = False
        self.match_sym = -1
        self.huff_tree: dict[tuple[int, int], int] = {}
        self.huff_min = 0
        self.huff_max = 0
        self.local_meta: dict[int, tuple[int, int, int]] = {}
        self.word_cache: dict[tuple[int, int], bytes] = {}

    def _load_shared(self) -> None:
        if self.shared_loaded or self.shared_len == 0:
            self.shared_loaded = True
            return
        at = self.shared_pos
        if self.dense:
            self.m.take(at, self.shared_len)
        if self.codec in (6, 7):
            a, b, flags, nb = struct.unpack("<HHBB", self.m.take(at, 6))
            raw_bands = self.m.take(at + 6, 2 * nb)
            if a + b > 256:
                raise ValueError("SR03 shared symbol count > 256")
            if self.codec == 6 and 6 + 2 * nb + a + 2 * b != self.shared_len:
                raise ValueError("SR03 codec 6 shared length mismatch")
            if self.codec == 7 and 6 + 2 * nb + a + 2 * (b + 1) > self.shared_len:
                raise ValueError("SR03 codec 7 shared length too small")
            lens: list[int] = []
            for i in range(nb):
                cnt = raw_bands[2 * i]
                blen = raw_bands[2 * i + 1]
                if cnt == 0 or not (1 <= blen <= 15):
                    raise ValueError("invalid band entry")
                lens.extend([blen] * cnt)
            active = sorted((l, s) for s, l in enumerate(lens) if l > 0)
            max_l = max(l for l, _ in active)
            if sum(1 << (max_l - l) for l, _ in active) > (1 << max_l):
                raise ValueError("Kraft sum > 1")
            code = 0
            prev = active[0][0]
            tree: dict[tuple[int, int], int] = {}
            for l, s in active:
                code <<= l - prev
                tree[(l, code)] = s
                code += 1
                prev = l
            self.huff_tree = tree
            self.huff_min = active[0][0]
            self.huff_max = max_l
            self.use_lz = bool(flags & 1)
            self.match_sym = len(lens) - 1 if self.use_lz else -1
            self.shared_leaves = a
            self.shared_rules = b
            self.shared_data_pos = at + 6 + 2 * nb
        else:
            a, b = struct.unpack("<HH", self.m.take(at, 4))
            if self.codec == 4 and 4 + a + 2 * b != self.shared_len:
                raise ValueError("SR01 shared length mismatch")
            self.shared_leaves = a
            self.shared_rules = b
            self.shared_data_pos = at + 4
        self.shared_loaded = True

    def _load_local(self, at: int, length: int) -> tuple[int, int, int]:
        if length == 0:
            return (0, 0, at)
        if at not in self.local_meta:
            if self.dense:
                self.m.take(at, length)
            a, b = struct.unpack("<HH", self.m.take(at, 4))
            if 4 + a + 2 * b != length:
                raise ValueError("local bank length mismatch")
            self.local_meta[at] = (a, b, at + 4)
        return self.local_meta[at]

    def _expand(self, sym: int, loc_at: int, loc_len: int) -> bytes:
        k = self.shared_leaves + self.shared_rules
        if sym < k:
            key = (self.shared_data_pos, sym)
            if key in self.word_cache:
                return self.word_cache[key]
            if sym < self.shared_leaves:
                res = self.m.take(self.shared_data_pos + sym, 1)
            else:
                r = sym - self.shared_leaves
                off = self.shared_data_pos + self.shared_leaves + 2 * r
                if self.codec in (3, 7):
                    lo, hi = struct.unpack("<HH", self.m.take(off, 4))
                    pool_base = self.shared_data_pos + self.shared_leaves + 2 * (self.shared_rules + 1)
                    if hi <= lo or pool_base + hi > self.shared_pos + self.shared_len:
                        raise ValueError("bad flat pool bounds")
                    res = self.m.take(pool_base + lo, hi - lo)
                else:
                    c1, c2 = struct.unpack("<BB", self.m.take(off, 2))
                    if max(c1, c2) >= sym:
                        raise ValueError("cyclic shared rule")
                    res = self._expand(c1, loc_at, loc_len) + self._expand(c2, loc_at, loc_len)
            self.word_cache[key] = res
            return res
        la, lb, lpos = self._load_local(loc_at, loc_len)
        key = (lpos, sym)
        if key in self.word_cache:
            return self.word_cache[key]
        j = sym - k
        if j >= la + lb:
            raise ValueError("unbound local sym")
        if j < la:
            res = self.m.take(lpos + j, 1)
        else:
            r = j - la
            c1, c2 = struct.unpack("<BB", self.m.take(lpos + la + 2 * r, 2))
            if max(c1, c2) >= sym:
                raise ValueError("cyclic local rule")
            res = self._expand(c1, loc_at, loc_len) + self._expand(c2, loc_at, loc_len)
        self.word_cache[key] = res
        return res

    def _decode_chunk(self, payload: bytes, raw_len: int, loc_at: int, loc_len: int) -> bytes:
        if self.codec == 0:
            return payload
        if self.codec in (1, 2):
            dd = None
            if self.codec == 2:
                dd = zstd.ZstdCompressionDict(self.m.take(self.shared_pos, self.shared_len))
            return zstd.ZstdDecompressor(dict_data=dd).decompress(payload)
        self._load_shared()
        la, lb, _ = self._load_local(loc_at, loc_len)
        if self.codec in (6, 7):
            bit_i = 0
            tot_bits = len(payload) * 8

            def rbits(w: int) -> int:
                nonlocal bit_i
                if bit_i + w > tot_bits:
                    raise ValueError("bitstream underrun")
                v = 0
                for _ in range(w):
                    b = (payload[bit_i >> 3] >> (7 - (bit_i & 7))) & 1
                    v = (v << 1) | b
                    bit_i += 1
                return v

            out = bytearray()
            toks: list[int] = []
            while len(out) < raw_len:
                code = rbits(self.huff_min)
                clen = self.huff_min
                while (clen, code) not in self.huff_tree:
                    if clen >= self.huff_max:
                        raise ValueError("bad huff codeword")
                    code = (code << 1) | rbits(1)
                    clen += 1
                sym = self.huff_tree[(clen, code)]
                if self.use_lz and sym == self.match_sym:
                    pt = len(toks)
                    if pt == 0:
                        raise ValueError("LZ at pos 0")
                    db = (pt - 1).bit_length() if pt > 1 else 0
                    dist = rbits(db) + 1
                    mlen = rbits(4) + 2
                    for _ in range(mlen):
                        tk = toks[len(toks) - dist]
                        toks.append(tk)
                        out.extend(self._expand(tk, loc_at, loc_len))
                else:
                    toks.append(sym)
                    out.extend(self._expand(sym, loc_at, loc_len))
            rem = tot_bits - bit_i
            if rem >= 8 or (rem > 0 and rbits(rem) != 0):
                raise ValueError("noncanonical padding")
            return bytes(out)

        total_syms = self.shared_leaves + self.shared_rules + la + lb
        width = max(1, (total_syms - 1).bit_length())
        stream = int.from_bytes(payload, "little")
        out = bytearray()
        used = 0
        while len(out) < raw_len:
            used += width
            if used > len(payload) * 8:
                raise ValueError("truncated fixed stream")
            out.extend(self._expand(stream & ((1 << width) - 1), loc_at, loc_len))
            stream >>= width
        if stream or len(payload) * 8 - used >= 8:
            raise ValueError("noncanonical fixed padding")
        return bytes(out)

    def read_range(self, name: str, start: int, end: int) -> bytes:
        fsize, loc_len, idx_pos = self.dir[name]
        if not (0 <= start < end <= fsize):
            raise ValueError("bad slice bounds")
        if self.codec == 5:
            return self.m.take(idx_pos + start, end - start)
        out = bytearray()
        for bi in range(start // self.block, (end - 1) // self.block + 1):
            lo, hi = struct.unpack("<II", self.m.take(idx_pos + 4 * bi, 8))
            bstart = bi * self.block
            rlen = min(fsize - bstart, self.block)
            chunk = self._decode_chunk(self.m.take(lo, hi - lo), rlen, idx_pos - loc_len, loc_len)
            if len(chunk) != rlen:
                raise ValueError("decoded chunk length mismatch")
            out.extend(chunk[max(0, start - bstart) : end - bstart])
        return bytes(out)


def verify_flat_pool_closure(dec: IndependentSR03, blob: bytes) -> None:
    if dec.codec not in (3, 7) or dec.shared_len == 0:
        return
    a = dec.shared_leaves
    b = dec.shared_rules
    off_pos = dec.shared_data_pos + a
    offs = struct.unpack(f"<{b + 1}H", blob[off_pos : off_pos + 2 * (b + 1)])
    assert offs[0] == 0, "flat pool offset[0] != 0"
    for i in range(b):
        assert offs[i + 1] > offs[i], "flat pool offsets not strictly increasing"
    pool_end = off_pos + 2 * (b + 1) + offs[-1]
    assert pool_end == dec.shared_pos + dec.shared_len, "flat pool length closure mismatch"


def audit_run(out_dir: Path) -> dict:
    manifest = json.loads((out_dir / "manifest.json").read_text())
    archives = json.loads((out_dir / "archives.json").read_text())
    files_data: dict[str, dict[str, bytes]] = {}
    for gname, gfiles in manifest["groups"].items():
        files_data[gname] = {
            fname: (out_dir / "raw_files" / gname / f"f{idx}.src").read_bytes()
            for idx, fname in enumerate(gfiles["order"])
        }
        for fname in gfiles["order"]:
            assert sha256_hex(files_data[gname][fname]) == gfiles["files"][fname]["sha256"]

    # 1. Whole-file reconstructions, SHA-256s, flat pool closure, and 100% byte accounting
    n_files_checked = 0
    blob_cache: dict[str, bytes] = {}
    for key, rec in archives.items():
        blob = (out_dir / "archives" / f"{key}.sr").read_bytes()
        assert sha256_hex(blob) == rec["sha256"], f"hash mismatch {key}"
        assert len(blob) == rec["size"], f"size mismatch {key}"
        blob_cache[key] = blob
        gname = rec["group"]
        dec = IndependentSR03(blob, dense=True)
        assert dec.order == list(files_data[gname].keys())
        for fname, raw in files_data[gname].items():
            got = dec.read_range(fname, 0, len(raw))
            assert got == raw, f"file mismatch {key}:{fname}"
            n_files_checked += 1
        verify_flat_pool_closure(dec, blob)
        if dec.shared_len:
            dec.m.take(dec.shared_pos, dec.shared_len)
        for fname in dec.order:
            _, llen, idx = dec.dir[fname]
            if llen:
                dec.m.take(idx - llen, llen)
        assert dec.m.total == len(blob), f"unaccounted bytes in {key}: {dec.m.total} != {len(blob)}"

    # 2. Independently verify every multi-read ledger row (bytes AND range-request counts!)
    n_multi_checked = 0
    with (out_dir / "multiread_ledgers.csv").open() as f:
        for row in csv.DictReader(f):
            key = row["archive"]
            gname = row["group"]
            dense = row["mode"] == "dense"
            visits = json.loads(row["visits_json"])
            dec = IndependentSR03(blob_cache[key], dense=dense)
            for fname, s, e in visits:
                got = dec.read_range(fname, s, e)
                assert got == files_data[gname][fname][s:e], f"partial mismatch {key} {fname}[{s}:{e}]"
            assert dec.m.total == int(row["total_bytes"]), (
                f"cost mismatch {key} {row['mode']} k={row['k']}: indep={dec.m.total} vs rec={row['total_bytes']}"
            )
            assert dec.m.raw_ops() == int(row["raw_range_ops"]), (
                f"raw_ops mismatch {key}: indep={dec.m.raw_ops()} vs rec={row['raw_range_ops']}"
            )
            assert dec.m.coalesced(0) == int(row["coalesced_gap0"]), (
                f"gap0 mismatch {key}: indep={dec.m.coalesced(0)} vs rec={row['coalesced_gap0']}"
            )
            assert dec.m.coalesced(64) == int(row["coalesced_gap64"]), (
                f"gap64 mismatch {key}: indep={dec.m.coalesced(64)} vs rec={row['coalesced_gap64']}"
            )
            n_multi_checked += 1

    # 3. Independently verify every disjoint later-hunk pair cost record
    n_later_checked = 0
    later_path = out_dir / "later.csv"
    if later_path.exists():
        later_arm_map = [
            ("zstd_256", "256-zstd-0", False),
            ("zstd_512", "512-zstd-0", False),
            ("zstd_1024", "1024-zstd-0", False),
            ("trained_256", "256-trained-256-0", False),
            ("trained_1024", "256-trained-1024-0", False),
            ("sr02_core", "256-sr02-core-256", False),
            ("sr02_core_dense", "256-sr02-core-256", True),
            ("sr02_core_local", "256-sr02-core-local-256", False),
            ("sr02_flat", "256-sr02-flat-256", False),
        ]
        with later_path.open() as f:
            for row in csv.DictReader(f):
                gname = row["group"]
                v1 = (row["first"], int(row["start"]), int(row["end"]))
                v2 = (row["second"], int(row["start2"]), int(row["end2"]))
                for col, suf, dense in later_arm_map:
                    if col not in row:
                        continue
                    key = f"{gname}-{suf}"
                    dec = IndependentSR03(blob_cache[key], dense=dense)
                    for fname, s, e in (v1, v2):
                        assert dec.read_range(fname, s, e) == files_data[gname][fname][s:e]
                    assert dec.m.total == int(row[col]), (
                        f"later cost mismatch {key} {v1}+{v2}: indep={dec.m.total} vs rec={row[col]}"
                    )
                    n_later_checked += 1

    res = dict(
        archives_checked=len(archives),
        whole_files_checked=n_files_checked,
        multiread_ledgers_checked=n_multi_checked,
        later_hunk_reads_checked=n_later_checked,
        status="PASSED",
    )
    (out_dir / "audit.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    return res


if __name__ == "__main__":
    audit_run(Path(sys.argv[1]))
