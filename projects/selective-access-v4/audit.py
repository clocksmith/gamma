"""Completely independent from-scratch SR04 verifier (shares ZERO code with writer.py,
reader.py, or predict.py).

Verifies:
  1. Full-archive container structure and 100% byte-for-byte file reconstruction for
     every SR04 codec (0, 1, 2, 5, 6, 8, 9).
  2. Pure layout isolation between Codec 6 (composed DAG) and Codec 8 (flat literal pool):
     identical alphabet, identical rule expansions, identical Huffman band table,
     identical local extensions, and BIT-FOR-BIT IDENTICAL compressed chunk payloads.
  3. Symmetric gap-charged transport accounting (logical_bytes, gap_bytes, wire_bytes,
     requests, effective_bytes at gap = 0, 64, 256) on every arm including zstd.
  4. Bit-exact SHA-256 parity between compiled C11 `sr04_bench verify`, independent Python
     re-decoding, and ground-truth raw source slices.
"""

from __future__ import annotations

import hashlib
import json
import struct
import subprocess
from pathlib import Path
import zstandard as zstd

MAGIC = b"SR04"
FLAG_LZ = 1


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class _AuditMeter:
    def __init__(self, blob: bytes) -> None:
        self.blob = blob
        self.seen = bytearray(len(blob))

    def take(self, at: int, n: int) -> bytes:
        if at < 0 or n < 0 or at + n > len(self.blob):
            raise AssertionError(f"out of bounds [{at}, {at + n}) vs {len(self.blob)}")
        if n:
            self.seen[at : at + n] = b"\x01" * n
        return self.blob[at : at + n]

    def intervals(self) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        i = 0
        n = len(self.seen)
        while i < n:
            lo = self.seen.find(1, i)
            if lo < 0:
                break
            hi = self.seen.find(0, lo)
            if hi < 0:
                hi = n
            out.append((lo, hi))
            i = hi
        return out

    def transport(self, gap: int, req_overhead: int = 0) -> dict[str, int]:
        exact = self.intervals()
        logical = sum(hi - lo for lo, hi in exact)
        if not exact:
            return {"logical_bytes": 0, "gap_bytes": 0, "wire_bytes": 0, "requests": 0, "effective_bytes": 0}
        merged: list[tuple[int, int]] = [exact[0]]
        for lo, hi in exact[1:]:
            if lo <= merged[-1][1] + gap:
                if hi > merged[-1][1]:
                    merged[-1] = (merged[-1][0], hi)
            else:
                merged.append((lo, hi))
        wire = sum(hi - lo for lo, hi in merged)
        reqs = len(merged)
        return {
            "logical_bytes": logical,
            "gap_bytes": wire - logical,
            "wire_bytes": wire,
            "requests": reqs,
            "effective_bytes": wire + req_overhead * reqs,
        }


def _parse_header_and_dir(blob: bytes, meter: _AuditMeter | None = None):
    def rd(at: int, n: int) -> bytes:
        return meter.take(at, n) if meter is not None else blob[at : at + n]

    magic, codec, block_size, n_files, core_size = struct.unpack("<4sBHHI", rd(0, 13))
    if magic != MAGIC:
        raise AssertionError(f"bad magic {magic!r}")
    if codec not in (0, 1, 2, 5, 6, 8, 9):
        raise AssertionError(f"bad codec {codec}")
    if (codec == 5) != (block_size == 0):
        raise AssertionError("direct codec block_size mismatch")
    pos = 13
    files: dict[str, tuple[int, int, int]] = {}
    order: list[str] = []
    for _ in range(n_files):
        (plen,) = struct.unpack("<H", rd(pos, 2))
        path = rd(pos + 2, plen).decode("utf-8")
        pos += 2 + plen
        raw_len, extra_len, idx = struct.unpack("<III", rd(pos, 12))
        pos += 12
        if path in files:
            raise AssertionError(f"duplicate path {path}")
        files[path] = (raw_len, extra_len, idx)
        order.append(path)
    base = pos
    if base + core_size > len(blob):
        raise AssertionError("core_size exceeds archive")
    return codec, block_size, n_files, core_size, base, files, order


def _build_huff(lengths: list[int]) -> tuple[dict[tuple[int, int], int], int, int]:
    active = sorted((l, s) for s, l in enumerate(lengths) if l > 0)
    if not active:
        raise AssertionError("empty Huffman lengths")
    max_l = max(l for l, _ in active)
    if sum(1 << (max_l - l) for l, _ in active) > (1 << max_l):
        raise AssertionError("Kraft sum > 1")
    tbl: dict[tuple[int, int], int] = {}
    code = 0
    prev = active[0][0]
    for l, s in active:
        code <<= l - prev
        tbl[(l, code)] = s
        code += 1
        prev = l
    return tbl, active[0][0], max_l


def _parse_band_header_standalone(blob: bytes, at: int, length: int, is_flat: bool, meter: _AuditMeter | None):
    def rd(p: int, n: int) -> bytes:
        return meter.take(p, n) if meter is not None else blob[p : p + n]

    a, b, flags, n_bands = struct.unpack("<HHBB", rd(at, 6))
    raw_bands = rd(at + 6, 2 * n_bands)
    data_pos = at + 6 + 2 * n_bands
    if a + b > 256:
        raise AssertionError("too many bank symbols")
    if not is_flat:
        if 6 + 2 * n_bands + a + 2 * b != length:
            raise AssertionError("composed bank size mismatch")
    else:
        if 6 + 2 * n_bands + a + 2 * (b + 1) > length:
            raise AssertionError("flat bank header exceeds bank length")
    lengths: list[int] = []
    bands: list[tuple[int, int]] = []
    for i in range(n_bands):
        cnt, bl = raw_bands[2 * i], raw_bands[2 * i + 1]
        if cnt == 0 or not (1 <= bl <= 15):
            raise AssertionError("invalid band entry")
        bands.append((cnt, bl))
        lengths.extend([bl] * cnt)
    tbl, min_l, max_l = _build_huff(lengths)
    use_lz = bool(flags & FLAG_LZ)
    match_sym = (len(lengths) - 1) if use_lz else -1
    return a, b, flags, bands, data_pos, (tbl, min_l, max_l, use_lz, match_sym)


class StandaloneDecoder:
    """Zero-shared-code SR04 decoder for audit verification."""

    def __init__(self, blob: bytes, *, dense: bool = True) -> None:
        self.blob = blob
        self.dense = dense
        self.meter = _AuditMeter(blob)
        (
            self.codec,
            self.block,
            self.n_files,
            self.core_size,
            self.base,
            self.files,
            self.order,
        ) = _parse_header_and_dir(blob, self.meter)
        self.shared_info = None
        self.shared_huff = None
        self.local_infos: dict[int, tuple] = {}
        self.local_huffs: dict[int, tuple] = {}
        self.memo: dict[tuple[int, int], bytes] = {}
        self._zdecomp: zstd.ZstdDecompressor | None = None

    def _ensure_shared(self):
        if self.shared_info is not None:
            return self.shared_info
        if not self.core_size:
            self.shared_info = (0, 0, self.base, False)
            return self.shared_info
        if self.dense:
            self.meter.take(self.base, self.core_size)
        is_flat = self.codec == 8
        a, b, _, _, data_pos, huff = _parse_band_header_standalone(
            self.blob, self.base, self.core_size, is_flat, self.meter
        )
        self.shared_huff = huff
        self.shared_info = (a, b, data_pos, is_flat)
        return self.shared_info

    def _ensure_local(self, at: int, length: int):
        if at in self.local_infos:
            return self.local_infos[at]
        if not length:
            info = (0, 0, at, False)
            self.local_infos[at] = info
            return info
        if self.dense or self.codec == 9:
            self.meter.take(at, length)
        if self.codec == 9:
            a, b, _, _, data_pos, huff = _parse_band_header_standalone(
                self.blob, at, length, False, self.meter
            )
            self.local_huffs[at] = huff
            info = (a, b, data_pos, False)
        else:
            a, b = struct.unpack("<HH", self.meter.take(at, 4))
            if a + b > 256 or 4 + a + 2 * b != length:
                raise AssertionError("bad local bank")
            info = (a, b, at + 4, False)
        self.local_infos[at] = info
        return info

    def _expand(self, t: int, sh: tuple, loc: tuple) -> bytes:
        k = sh[0] + sh[1]
        is_sh = t < k
        leaves, rules, pos, is_flat = sh if is_sh else loc
        key = (pos, t)
        if key in self.memo:
            return self.memo[key]
        j = t if is_sh else t - k
        if j >= leaves + rules:
            raise AssertionError("token ID out of range")
        if j < leaves:
            res = self.meter.take(pos + j, 1)
        else:
            r = j - leaves
            if is_flat:
                lo, hi = struct.unpack("<HH", self.meter.take(pos + leaves + 2 * r, 4))
                pool_base = pos + leaves + 2 * (rules + 1)
                if hi <= lo or pool_base + hi > self.base + self.core_size:
                    raise AssertionError("bad flat pool offset")
                res = self.meter.take(pool_base + lo, hi - lo)
            else:
                a, b = struct.unpack("<BB", self.meter.take(pos + leaves + 2 * r, 2))
                if max(a, b) >= t:
                    raise AssertionError("cyclic rule")
                res = self._expand(a, sh, loc) + self._expand(b, sh, loc)
        if len(res) > self.block:
            raise AssertionError("expansion exceeds block size")
        self.memo[key] = res
        return res

    def _decode_chunk(self, payload: bytes, raw_len: int, index: int, extra: int) -> bytes:
        if self.codec == 0:
            return payload
        if self.codec in (1, 2):
            if self._zdecomp is None:
                d = zstd.ZstdCompressionDict(self.meter.take(self.base, self.core_size)) if self.codec == 2 else None
                self._zdecomp = zstd.ZstdDecompressor(dict_data=d)
            return self._zdecomp.decompress(payload)

        if self.codec == 9:
            sh = (0, 0, self.base, False)
            loc = self._ensure_local(index - extra, extra)
            tbl, min_l, max_l, use_lz, match_sym = self.local_huffs[index - extra]
        else:
            sh = self._ensure_shared()
            loc = self._ensure_local(index - extra, extra)
            assert self.shared_huff is not None
            tbl, min_l, max_l, use_lz, match_sym = self.shared_huff

        bits_total = len(payload) * 8
        bp = 0

        def rbits(w: int) -> int:
            nonlocal bp
            if w == 0:
                return 0
            if bp + w > bits_total:
                raise AssertionError("truncated bitstream")
            val = 0
            rem = w
            while rem > 0:
                bi = bp >> 3
                bo = bp & 7
                take = min(rem, 8 - bo)
                val = (val << take) | ((payload[bi] >> (8 - bo - take)) & ((1 << take) - 1))
                bp += take
                rem -= take
            return val

        out = bytearray()
        toks: list[int] = []
        while len(out) < raw_len:
            code = rbits(min_l)
            cl = min_l
            while (cl, code) not in tbl:
                if cl >= max_l:
                    raise AssertionError("invalid Huffman code")
                code = (code << 1) | rbits(1)
                cl += 1
            sym = tbl[(cl, code)]
            if use_lz and sym == match_sym:
                pt = len(toks)
                if pt == 0:
                    raise AssertionError("LZ match at pos 0")
                db = (pt - 1).bit_length() if pt > 1 else 0
                dist = rbits(db) + 1
                if dist > pt:
                    raise AssertionError("LZ dist out of bounds")
                mlen = rbits(4) + 2
                for _ in range(mlen):
                    tok = toks[len(toks) - dist]
                    toks.append(tok)
                    out.extend(self._expand(tok, sh, loc))
            else:
                toks.append(sym)
                out.extend(self._expand(sym, sh, loc))
        rem = bits_total - bp
        if rem >= 8 or (rem > 0 and rbits(rem) != 0):
            raise AssertionError("noncanonical padding")
        if len(out) != raw_len:
            raise AssertionError(f"decoded len {len(out)} != {raw_len}")
        return bytes(out)

    def read(self, path: str, start: int, end: int) -> bytes:
        raw_len, extra, index = self.files[path]
        if not (0 <= start < end <= raw_len):
            raise AssertionError("invalid slice")
        if self.codec == 5:
            return self.meter.take(index + start, end - start)
        res = bytearray()
        for bi in range(start // self.block, (end - 1) // self.block + 1):
            lo, hi = struct.unpack("<II", self.meter.take(index + 4 * bi, 8))
            bstart = bi * self.block
            n = min(raw_len - bstart, self.block)
            dec = self._decode_chunk(self.meter.take(lo, hi - lo), n, index, extra)
            res.extend(dec[max(0, start - bstart) : end - bstart])
        return bytes(res)


def verify_layout_isolation(composed_blob: bytes, flat_iso_blob: bytes) -> dict:
    """Independently prove Codec 6 (composed) and Codec 8 (flat-iso) share the EXACT same
    vocabulary, expanded rule strings, Huffman band table, local extensions, and
    byte-for-byte identical compressed chunk payloads."""
    c_codec, c_bs, c_nf, c_cs, c_base, c_files, c_ord = _parse_header_and_dir(composed_blob)
    f_codec, f_bs, f_nf, f_cs, f_base, f_files, f_ord = _parse_header_and_dir(flat_iso_blob)

    if c_codec != 6 or f_codec != 8:
        raise AssertionError(f"expected codecs (6, 8), got ({c_codec}, {f_codec})")
    if c_bs != f_bs or c_nf != f_nf or c_ord != f_ord:
        raise AssertionError("container header or file ordering mismatch")

    ca, cb, cflags, cbands, cpos, _ = _parse_band_header_standalone(composed_blob, c_base, c_cs, False, None)
    fa, fb, fflags, fbands, fpos, _ = _parse_band_header_standalone(flat_iso_blob, f_base, f_cs, True, None)
    if (ca, cb, cflags, cbands) != (fa, fb, fflags, fbands):
        raise AssertionError("shared vocabulary/Huffman band header mismatch")

    c_leaves = composed_blob[cpos : cpos + ca]
    f_leaves = flat_iso_blob[fpos : fpos + fa]
    if c_leaves != f_leaves:
        raise AssertionError("common byte leaves differ")

    # Expand every Codec 6 DAG rule and compare string-for-string with Codec 8 flat literal pool
    c_words = [bytes([b]) for b in c_leaves]
    c_rule_pos = cpos + ca
    for r in range(cb):
        a, b = composed_blob[c_rule_pos + 2 * r], composed_blob[c_rule_pos + 2 * r + 1]
        if max(a, b) >= len(c_words):
            raise AssertionError("cyclic rule in Codec 6")
        c_words.append(c_words[a] + c_words[b])

    f_off_pos = fpos + fa
    f_offsets = struct.unpack(f"<{fb + 1}H", flat_iso_blob[f_off_pos : f_off_pos + 2 * (fb + 1)])
    f_pool_pos = f_off_pos + 2 * (fb + 1)
    if f_pool_pos + f_offsets[-1] != f_base + f_cs:
        raise AssertionError("Codec 8 flat literal pool does not exactly close shared bank")

    for r in range(fb):
        lo, hi = f_offsets[r], f_offsets[r + 1]
        if hi <= lo:
            raise AssertionError("non-increasing flat pool offset")
        flat_word = flat_iso_blob[f_pool_pos + lo : f_pool_pos + hi]
        if flat_word != c_words[ca + r]:
            raise AssertionError(f"rule {r} mismatch: composed={c_words[ca + r]!r} vs flat={flat_word!r}")

    # Verify byte-for-byte identical local banks and chunk payloads across every file & chunk
    total_chunks = 0
    h_comp = hashlib.sha256()
    h_flat = hashlib.sha256()
    for path in c_ord:
        cr, ce, ci = c_files[path]
        fr, fe, fi = f_files[path]
        if cr != fr or ce != fe:
            raise AssertionError(f"file metadata mismatch on {path}")
        c_loc = composed_blob[ci - ce : ci]
        f_loc = flat_iso_blob[fi - fe : fi]
        if c_loc != f_loc:
            raise AssertionError(f"local extension differs on {path}")
        n_blk = (cr + c_bs - 1) // c_bs
        c_offs = struct.unpack(f"<{n_blk + 1}I", composed_blob[ci : ci + 4 * (n_blk + 1)])
        f_offs = struct.unpack(f"<{n_blk + 1}I", flat_iso_blob[fi : fi + 4 * (n_blk + 1)])
        for bi in range(n_blk):
            c_chunk = composed_blob[c_offs[bi] : c_offs[bi + 1]]
            f_chunk = flat_iso_blob[f_offs[bi] : f_offs[bi + 1]]
            if c_chunk != f_chunk:
                raise AssertionError(f"chunk payload mismatch on {path} block {bi}")
            h_comp.update(c_chunk)
            h_flat.update(f_chunk)
            total_chunks += 1

    return {
        "n_files": c_nf,
        "n_leaves": ca,
        "n_rules": cb,
        "n_chunks_identical": total_chunks,
        "composed_shared_bank_bytes": c_cs,
        "flat_iso_shared_bank_bytes": f_cs,
        "shared_bank_delta_bytes": f_cs - c_cs,
        "archive_delta_bytes": len(flat_iso_blob) - len(composed_blob),
        "chunks_sha256": h_comp.hexdigest(),
        "chunks_sha256_match": h_comp.hexdigest() == h_flat.hexdigest(),
    }


def verify_archive_full(blob: bytes, raw_files: dict[str, bytes]) -> dict:
    """Verify 100% file reconstruction and 100% archive byte coverage in dense mode."""
    dec = StandaloneDecoder(blob, dense=True)
    if set(dec.files.keys()) != set(raw_files.keys()):
        raise AssertionError("archive file set mismatch")
    for path, raw in raw_files.items():
        got = dec.read(path, 0, len(raw))
        if got != raw:
            raise AssertionError(f"reconstruction mismatch on {path}")
    tr0 = dec.meter.transport(gap=0, req_overhead=0)
    if tr0["logical_bytes"] != len(blob):
        raise AssertionError(
            f"full-archive byte coverage incomplete: {tr0['logical_bytes']} != {len(blob)}"
        )
    return {"n_files": len(raw_files), "archive_bytes": len(blob), "full_coverage_ok": True}


def verify_session_ledger(
    blob: bytes,
    raw_files: dict[str, bytes],
    visits: list[tuple[str, int, int]],
    *,
    dense: bool,
    expected_by_gap: dict[int, dict[str, int]] | None = None,
) -> dict:
    """Independently decode a session, check exact bytes against raw_files, and verify
    gap-charged transport metrics across gap in {0, 64, 256}."""
    dec = StandaloneDecoder(blob, dense=dense)
    sha = hashlib.sha256()
    for fn, s, e in visits:
        got = dec.read(fn, s, e)
        exp = raw_files[fn][s:e]
        if got != exp:
            raise AssertionError(f"session slice mismatch on {fn}[{s}:{e}]")
        sha.update(got)
    out = {}
    for gap in (0, 64, 256):
        tr = dec.meter.transport(gap=gap, req_overhead=0)
        out[gap] = tr
        if expected_by_gap is not None and gap in expected_by_gap:
            for k in ("logical_bytes", "gap_bytes", "wire_bytes", "requests"):
                if tr[k] != expected_by_gap[gap][k]:
                    raise AssertionError(
                        f"transport mismatch gap={gap} key={k}: audit={tr[k]} vs recorded={expected_by_gap[gap][k]}"
                    )
    return {"sha256": sha.hexdigest(), "transport": out}


def verify_c_decoder_parity(
    c_bin: Path,
    archive_path: Path,
    dense: bool,
    sessions_tsv: Path,
    raw_files: dict[str, bytes],
    sessions: list[dict],
) -> dict:
    """Invoke compiled C11 `sr04_bench verify` and verify 100% SHA-256 identity against raw files."""
    proc = subprocess.run(
        [str(c_bin), "verify", str(archive_path), "1" if dense else "0", str(sessions_tsv)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    if len(rows) != len(sessions):
        raise AssertionError(f"C verify count mismatch: {len(rows)} != {len(sessions)}")
    for row, sess in zip(rows, sessions):
        if row["session_id"] != sess["session_id"]:
            raise AssertionError(f"session_id mismatch {row['session_id']} != {sess['session_id']}")
        h = hashlib.sha256()
        total = 0
        for fn, s, e in sess["visits"]:
            chunk = raw_files[fn][s:e]
            h.update(chunk)
            total += len(chunk)
        if row["bytes"] != total or row["sha256"] != h.hexdigest():
            raise AssertionError(
                f"C decoder parity failure on {sess['session_id']}: "
                f"got ({row['bytes']}, {row['sha256']}) vs expected ({total}, {h.hexdigest()})"
            )
    return {"n_sessions_verified": len(sessions), "c_parity_ok": True}
