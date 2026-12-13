"""Synthetic scalar and split-shard tests. No model input required."""
from bisect import bisect_left
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import tempfile
import unittest

import verify_matrices as audit
import numpy as np


# Independently enumerate the finite half lattice using struct only for
# decoding. Scalar rounding compares actual distances and parity.
GRID = tuple(struct.unpack("<e", struct.pack("<H", w))[0] for w in range(0x7c00))
ALPHABET = tuple([*range(256), *range(256, 512, 2), *range(512, 1024, 4),
                  *range(1024, 0x7c00, 8)])
INDEX = {mag: i for i, mag in enumerate(ALPHABET)}


def nearest(x, exhaustive=False):
    value = abs(x)
    high = bisect_left(GRID, value)
    choices = range(len(GRID)) if exhaustive else range(max(0, high-1), min(len(GRID), high+1))
    mag = min(choices, key=lambda w: (abs(GRID[w] - value), w % 2))
    return mag | (0x8000 if math.copysign(1, x) < 0 else 0)


def decode_half(word):
    return struct.unpack("<e", struct.pack("<H", word))[0]


def source_half(bf):
    return nearest(struct.unpack("<f", struct.pack("<I", bf << 16))[0])


def scalar_inject(word, dword, full=False):
    if dword & 0x7fff == 0:
        return word
    if dword & 0x8000:
        return 0x8000 ^ scalar_inject(word ^ 0x8000, dword ^ 0x8000, full)
    d = GRID[dword]
    j = INDEX[word & 0x7fff]
    if word & 0x8000:
        r = nearest(decode_half(word) + d, full)
        rank = -1 - (r & 0x7fff) if r & 0x8000 else r
        rank = min(rank, dword - 1 - j)
        return 0x8000 + (-1-rank) if rank < 0 else rank
    current = max(nearest(GRID[word] + d, full), dword + j)
    if j == 0:
        return current
    previous = max(nearest(GRID[ALPHABET[j-1]] + d, full), dword + j - 1)
    return max(current, previous + 1)


def pack(words):
    return b"".join(struct.pack("<H", int(w)) for w in words)


def scalar_matrix(bf, a, b):
    original, installed, losses, norms = [], [], [], []
    drift = 0
    for r in range(len(b)):
        for c in range(len(a[0])):
            w = source_half(int(bf[r, c]))
            x = decode_half(w)
            d = 0.0
            for k in range(4):
                d += float(b[r, k]) * float(a[k, c])
            code = scalar_inject(w, nearest(d))
            original.append(w)
            installed.append(code)
            drift += nearest(decode_half(nearest(x + d)) - d) != w
            losses.append(((decode_half(code) - x) - d)**2)
            norms.append(d*d)
    denom = math.fsum(norms)
    return dict(bf16_sha=sha256(pack(bf.flat)).hexdigest(),
                fp16_sha=sha256(pack(original)).hexdigest(),
                installed_sha=sha256(pack(installed)).hexdigest(),
                ordinary_drift=drift,
                relative_error=math.sqrt(math.fsum(losses)/denom) if denom else None)


class IntegerPathTests(unittest.TestCase):
    def test_nearest_enumeration_including_signed_zero_and_subnormals(self):
        source = [0, 0x8000, 1, 0x8001, 2, 0x8002, 0x1fe, 0x200, 0x8200, 0x7bf8, 0xfbf8]
        for d in (0, 0x8000, 1, 0x8001, 0x605, 0x8605, 0x3400, 0xb400):
            actual = audit.install(np.array(source, dtype="<u2"), np.full(len(source), d, dtype="<u2"))
            expected = [scalar_inject(x, d, full=True) for x in source]
            self.assertEqual(actual.tobytes(), pack(expected))
        self.assertEqual(scalar_inject(0x1fe, 0x605), 0x802)
        self.assertEqual(scalar_inject(0x200, 0x605), 0x803)

    def test_all_signed_half_codes_and_all_midpoint_neighbors(self):
        base = np.asarray(GRID)
        centers = (base[1:] + base[:-1]) / 2
        for sign in (1, -1):
            mask = 0 if sign > 0 else 0x8000
            low = np.arange(len(centers), dtype=np.int64)
            np.testing.assert_array_equal(audit.to_half(sign * base), np.arange(len(GRID)) | mask)
            for x, expected in ((centers, low + low % 2),
                                (np.nextafter(centers, 0.0), low),
                                (np.nextafter(centers, np.inf), low + 1)):
                np.testing.assert_array_equal(audit.to_half(sign * x), expected | mask)
        for bad in (np.nan, np.inf, -np.inf, 65520.0, -65520.0):
            with self.assertRaises(ValueError):
                audit.to_half(np.array([bad]))

    def test_all_finite_source_conversions(self):
        bf = list(range(0x4780)) + list(range(0x8000, 0xc780))
        out = audit.source_words(np.array(bf, dtype="<u2"))
        self.assertEqual(out.tobytes(), pack(source_half(v) for v in bf))
        for value in (0x4780, 0x7f80, 0xff81):
            with self.assertRaises(ValueError):
                audit.source_words(np.array([value], dtype="<u2"))
        with self.assertRaises(ValueError):
            audit.install(np.array([0], dtype="<u2"), np.array([0x3401], dtype="<u2"))

    def test_ordinary_unrounded_shift_and_signed_zero_drift(self):
        original = np.array([0x8000, 0, 1, 0x8001, 0x200, 0x3c00], dtype="<u2")
        shifts = np.array([0.0, 0.0, 2**-25, -2**-25, 2**-18 + 2**-25, .125 + 2**-13])
        out, drift, _, _ = audit.tile_audit(original, audit.to_double(original), shifts)
        raw = [int(w) for w in original]
        expected = [nearest(decode_half(nearest(decode_half(w) + d)) - d) for w, d in zip(raw, shifts)]
        self.assertEqual(drift, sum(a != b for a, b in zip(expected, raw)))
        self.assertEqual(expected[0], 0)
        self.assertEqual(out[0], 0x8000)
        self.assertNotEqual(expected, [nearest(decode_half(nearest(decode_half(w) +
                            decode_half(nearest(d)))) - decode_half(nearest(d))) for w, d in zip(raw, shifts)])

    def test_ordered_binary64_products(self):
        a = np.array([[2**55, 1], [1, 2**-26], [-2**55, -1], [.125, 0]], dtype="<f4")
        b = np.ones((1, 4), dtype="<f4")
        np.testing.assert_array_equal(audit.dense_delta(a, b), [[.125, 2**-26]])


class StreamTests(unittest.TestCase):
    def test_all_nine_synthetic_matrices_and_partial_tile(self):
        here = Path(__file__).resolve().parent
        rows, cols = 5, 16
        bf_codes = [0, 0x8000, 0x3300, 0x3380, 0xb380, 0x3301, 0x37ff, 0x3800,
                    0xb800, 0x3f80, 0xbf80, 0x3d31, 0x477f, 0xc77f, 1, 0x8001]
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            wd = Path(tmp)
            root = wd / "synthetic"
            root.mkdir()
            manifest = {"tensors": {}, "shards": []}
            matrices, factors = {}, {}
            for s, site in enumerate((11, 17, 23)):
                matrix = np.array([np.roll(bf_codes, s + r) for r in range(rows)], dtype="<u2")
                matrices[site] = matrix
                raw = matrix.tobytes()
                meta = {"dtype": "BF16", "shape": [rows, cols], "size": len(raw)}
                cuts = ([0, len(raw)] if s == 0 else [0, 7, len(raw)] if s == 1
                        else [0, 5, 67, 127, len(raw)])
                spans = []
                for lo, hi in zip(cuts, cuts[1:]):
                    idx = len(manifest["shards"])
                    name = f"block{idx}.bin"
                    manifest["shards"].append({"filename": name})
                    (root / name).write_bytes(b"pad" + raw[lo:hi] + b"trailer")
                    key = "shard" if idx % 2 else "shardIndex"
                    spans.append({key: idx, "offset": 3, "size": hi - lo})
                if s == 0:
                    meta.update(spans[0])
                else:
                    meta["spans"] = spans
                manifest["tensors"][f"model.layers.{site}.self_attn.o_proj.linear.weight"] = meta
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            rng = np.random.default_rng(507)
            for t, task in enumerate(("intake", "appeal", "release")):
                raw = bytearray()
                for site in (11, 17, 23):
                    a = rng.uniform(-.01, .01, (4, cols)).astype("<f4")
                    b = rng.uniform(-.01, .01, (rows, 4)).astype("<f4")
                    a[:, :9] = 0
                    a[0, :9] = [0, 0, 2**-25, 2**-24, -2**-24, -2**-25,
                                 GRID[0x605], GRID[0x605], -GRID[0x605]]
                    b[:, 0] = [1, -1, 1, -1, 1]
                    if (t, site) == (2, 23):
                        b.fill(0)
                    raw.extend(a.tobytes())
                    raw.extend(b.tobytes())
                    factors[task, site] = a, b
                (wd / (task + ".f32")).write_bytes(raw)
            out = audit.audit(root, wd, rows=rows, cols=cols, tile_rows=2)
            self.assertEqual([(entry["task"], entry["site"]) for entry in out], list(factors))
            self.assertEqual(len(out), 9)
            for entry in out:
                key = entry["task"], entry["site"]
                target = scalar_matrix(matrices[entry["site"]], *factors[key])
                for field in ("bf16_sha", "fp16_sha", "installed_sha", "ordinary_drift"):
                    self.assertEqual(entry[field], target[field], (key, field))
                if target["relative_error"] is None:
                    self.assertIsNone(entry["relative_error"])
                else:
                    self.assertAlmostEqual(entry["relative_error"], target["relative_error"], places=13)
            (root / "block1.bin").write_bytes(b"short")
            with self.assertRaisesRegex(ValueError, "truncated"):
                audit.audit(root, wd, rows=rows, cols=cols, tile_rows=2)
            (wd / "intake.f32").write_bytes(b"short")
            with self.assertRaisesRegex(ValueError, "wrong byte length"):
                audit.audit(root, wd, rows=rows, cols=cols, tile_rows=2)


if __name__ == "__main__":
    unittest.main()
