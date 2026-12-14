"""Unit and corruption tests for SR03 writer, reader, range-request meters, and zero-parameter predictor."""

from __future__ import annotations

import struct
import unittest

from predict import ZeroParamPredictor
from reader import Reader, count_coalesced_intervals
from writer import encode


def make_synthetic_corpus() -> dict[str, bytes]:
    common = b"def compute_metric(values, threshold=0.5):\n    return sum(v for v in values if v > threshold)\n"
    return {
        f"mod_{i}.py": (
            common * 4
            + f"class Handler_{i}:\n    def run_{i}(self, x):\n        return compute_metric(x) + {i}\n".encode() * 6
            + bytes([65 + (i % 26)]) * 12
        )
        for i in range(6)
    }


class TestSR03(unittest.TestCase):
    def setUp(self) -> None:
        self.files = make_synthetic_corpus()

    def test_roundtrip_all_arms_and_blocks(self) -> None:
        arms = [
            (0, "direct", 0),
            (256, "raw", 0),
            (256, "zstd", 0),
            (512, "zstd", 0),
            (1024, "zstd", 0),
            (2048, "zstd", 0),
            (4096, "zstd", 0),
            (8192, "zstd", 0),
            (256, "trained-256", 0),
            (256, "trained-1024", 0),
            (256, "core", 256),
            (256, "sr02-core", 256),
            (256, "sr02-core-local", 256),
            (256, "sr02-flat", 256),
        ]
        for bsz, kind, lim in arms:
            with self.subTest(block=bsz, kind=kind):
                blob = encode(self.files, bsz, kind, lim)
                r_dense = Reader(blob, dense=True)
                self.assertEqual(list(r_dense.files), list(self.files))
                for name, raw in self.files.items():
                    self.assertEqual(r_dense.read(name, 0, len(raw)), raw)
                self.assertEqual(sum(r_dense.io.cost.values()), len(blob))

                # Lazy single-range read should match exact slice and use <= dense bytes
                r_lazy = Reader(blob, dense=False)
                name0 = "mod_0.py"
                got = r_lazy.read(name0, 17, 300)
                self.assertEqual(got, self.files[name0][17:300])
                self.assertLessEqual(sum(r_lazy.io.cost.values()), len(blob))
                self.assertGreaterEqual(r_lazy.io.raw_range_ops(), r_lazy.io.coalesced_ranges(gap=0))
                self.assertGreaterEqual(r_lazy.io.coalesced_ranges(gap=0), r_lazy.io.coalesced_ranges(gap=64))

    def test_coalesced_interval_math(self) -> None:
        ranges = [
            ("directory", 0, 13, 13),
            ("directory", 13, 20, 20),   # contiguous with [0, 13)
            ("shared", 50, 6, 6),        # gap = 17 from 33
            ("shared", 80, 2, 2),        # gap = 24 from 56
            ("payload", 500, 100, 100),  # gap = 418 from 82
        ]
        self.assertEqual(count_coalesced_intervals(ranges, gap=0), 4)
        self.assertEqual(count_coalesced_intervals(ranges, gap=20), 3)
        self.assertEqual(count_coalesced_intervals(ranges, gap=64), 2)

    def test_codec7_flat_uses_fewer_shared_range_ops_than_composed_or_valid(self) -> None:
        blob_comp = encode(self.files, 256, "sr02-core", 256)
        blob_flat = encode(self.files, 256, "sr02-flat", 256)
        self.assertEqual(blob_comp[4], 6)
        self.assertEqual(blob_flat[4], 7)
        # Flat literal shared bank must be larger than composed 2-byte DAG rules
        comp_shared = struct.unpack("<I", blob_comp[9:13])[0]
        flat_shared = struct.unpack("<I", blob_flat[9:13])[0]
        self.assertGreater(flat_shared, comp_shared)

    def test_corruption_rejected_codec6_and_codec7(self) -> None:
        # Codec 6 exact shared bank length check
        blob6 = bytearray(encode(self.files, 256, "sr02-core", 256))
        orig_sh6 = struct.unpack("<I", blob6[9:13])[0]
        bad6 = bytearray(blob6)
        bad6[9:13] = struct.pack("<I", max(1, orig_sh6 - 5))
        with self.assertRaises(ValueError):
            Reader(bytes(bad6), dense=False).read("mod_0.py", 0, 100)

        # Codec 7 header/offset-table minimum length check + out-of-bounds flat pool check
        blob7 = bytearray(encode(self.files, 256, "sr02-flat", 256))
        bad7 = bytearray(blob7)
        bad7[9:13] = struct.pack("<I", 10)
        with self.assertRaises(ValueError):
            Reader(bytes(bad7), dense=False).read("mod_0.py", 0, 100)

        r7 = Reader(bytes(blob7), dense=False)
        a, b, flags, nb = struct.unpack("<HHBB", blob7[r7.base : r7.base + 6])
        off_table = r7.base + 6 + 2 * nb + a
        bad7_oob = bytearray(blob7)
        for ri in range(b):
            bad7_oob[off_table + 2 * (ri + 1) : off_table + 2 * (ri + 2)] = struct.pack("<H", 60000)
        with self.assertRaises(ValueError):
            Reader(bytes(bad7_oob), dense=False).read("mod_0.py", 0, 256)

        # Noncanonical trailing byte on Codec 6/7 payload must fail
        for kind in ("sr02-core", "sr02-flat"):
            blob = bytearray(encode(self.files, 256, kind, 256))
            r = Reader(bytes(blob), dense=False)
            _, _, idx = r.files["mod_0.py"]
            lo, hi = struct.unpack("<II", blob[idx : idx + 8])
            bad2 = bytearray(blob)
            bad2[idx + 4 : idx + 8] = struct.pack("<I", hi + 1)
            with self.assertRaises(ValueError):
                Reader(bytes(bad2), dense=False).read("mod_0.py", 0, 64)

    def test_zero_param_predictor_runs_without_queries(self) -> None:
        sr_blob = encode(self.files, 256, "sr02-core", 256)
        base_blobs = {f"zstd-{m}": encode(self.files, m, "zstd", 0) for m in (256, 512, 1024)}
        sizes = {k: len(v) for k, v in self.files.items()}
        pred = ZeroParamPredictor(sr_blob, base_blobs, sizes, dense=False)
        v_short = [("mod_0.py", 0, 64)]
        v_long = [(f"mod_{i}.py", 0, 700) for i in range(6)]
        d1 = pred.predict_delta(v_short, "zstd-256")
        d6 = pred.predict_delta(v_long, "zstd-256")
        self.assertGreater(d6, d1)
        best_short = pred.predict_best_zstd_name([v_short], list(base_blobs.keys()))
        self.assertIn(best_short, base_blobs)


if __name__ == "__main__":
    unittest.main()
