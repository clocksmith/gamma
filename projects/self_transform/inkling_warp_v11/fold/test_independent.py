"""Run python3 -B -m unittest -v test_independent. All files are synthetic."""
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

import independent as checker


def payload(words):
    return b"".join(int(x).to_bytes(2, "little", signed=False) for x in words)


def centered(rows):
    means = [sum(col, Fraction()) / len(rows) for col in zip(*rows)]
    return [[x - avg for x, avg in zip(row, means)] for row in rows]


def energy(rows):
    value = len(rows) * sum(x*x for row in centered(rows) for x in row)
    assert value.denominator == 1
    return str(value.numerator)


def toy():
    """Use direct column means and explicit Fractions as the reference."""
    words = [[(0x3c00 + 97*i + 37*j) | (((i + j//2) % 2) << 15) for j in range(7)]
             for i in range(4)]
    words[0][0], words[1][0] = 0x1c00, 0xdbff  # exact signed headroom limits
    raw = payload(w for row in words for w in row)
    signs = [[(-1)**bin(i & c).count("1") for c in range(7)] for i in range(4)]
    w = [[Fraction(struct.unpack("<f", (code << 16).to_bytes(4, "little"))[0])
          for code in row] for row in words]
    x = [[v * 2**133 for v in row] for row in w]
    z = [[2 * (code % 32768) + int(code >= 32768) - 30720 for code in row] for row in words]
    active = payload((z[i][j] + 8192 * signs[i][j]) % 65536 for i in range(4) for j in range(7))
    root = sha256(raw).hexdigest()
    state = {"initial": root, "active": {"sha": sha256(active).hexdigest()},
             "inverse": {"sha": root},
             "exact": {"base_num": energy(x), "deviation_num": energy(z)}}
    m = centered([[Fraction(sign, 16) - value for sign, value in zip(cs, ws)]
                  for cs, ws in zip(signs, w)])
    matrix = [[sum(a*b for a, b in zip(left, right)) for right in m] for left in m]
    denominator = 3 * math.lcm(*(v.denominator for row in matrix for v in row))
    record = {"d": denominator, "root": root,
              "gram": [[int(v * denominator) for v in row] for row in matrix]}
    return raw, state, record


def fake_checkpoint(root, distinct=True, spans=True):
    stride = 4608
    size = 200058 * stride
    raw = b"".join((0x3c00 + (i if distinct else 0)).to_bytes(2, "little") * 2304
                   for i in range(90))
    meta = {"shape": [200058, 2304], "dtype": "BF16", "size": size}
    shards = [{"filename": f"s{i}.bin"} for i in range(4)]
    if spans:
        cut = [0, stride*32 + 1, stride*66 + 37, len(raw), size]
        meta["spans"] = []
        for i, (lo, hi) in enumerate(zip(cut, cut[1:])):
            key = "shard" if i % 2 == 0 else "shardIndex"
            meta["spans"].append({key: i, "offset": 5, "size": hi-lo})
            # A fourth shard not touched by any selected row deliberately does not exist.
            if i < 3:
                (root / shards[i]["filename"]).write_bytes(b"start" + raw[lo:hi])
    else:
        meta.update(shardIndex=0, offset=3)
        (root / "s0.bin").write_bytes(b"abc" + raw)
    manifest = json.dumps({"tensors": {"lm_head.weight": meta}, "shards": shards}).encode()
    (root / "manifest.json").write_bytes(manifest)
    requested = list(range(32, 58)) + list(range(64, 90)) + list(range(15, 25)) + [10, 14]
    return sha256(manifest).hexdigest(), b"".join(raw[i*stride:(i+1)*stride] for i in requested)


class AlgebraTests(unittest.TestCase):
    def test_fraction_reference_and_integer_endpoints(self):
        raw, initial, gram = toy()
        report = checker.verify(raw, initial, gram, 4, 7)
        self.assertTrue(report["verified"])
        self.assertEqual(report["words"], 28)
        self.assertEqual(report["gram_entries"], 16)
        self.assertEqual(report["inverse"], initial["initial"])
        self.assertEqual(report["base_num"], initial["exact"]["base_num"])
        self.assertEqual(report["deviation_num"], initial["exact"]["deviation_num"])
        self.assertEqual(checker.scaled_bf16(1), 1)
        self.assertEqual(checker.scaled_bf16(0x8001), -1)
        self.assertEqual(checker.scaled_bf16(0x3f80), 2**133)

    def test_wrong_initial_active_inverse_and_exact_values(self):
        raw, state, gram = toy()
        for field in ("initial", "active", "inverse", "base_num", "deviation_num"):
            bad = deepcopy(state)
            if field == "initial":
                bad[field] = "0" * 64
            elif field in ("active", "inverse"):
                bad[field]["sha"] = "1" * 64
            else:
                bad["exact"][field] = str(int(bad["exact"][field]) + 1)
            with self.subTest(field=field), self.assertRaises(ValueError):
                checker.verify(raw, bad, gram, 4, 7)
        with self.assertRaises(ValueError):
            checker.verify(raw[2:], state, gram, 4, 7)

    def test_invalid_bf16_and_off_by_one_headroom(self):
        raw, state, gram = toy()
        for bad, error in ((0x9bff, "range"), (0x5c00, "range"), (0x7f80, "nonfinite"),
                           (0xff81, "nonfinite"), (0, "range"), (0x8000, "range")):
            changed = bad.to_bytes(2, "little") + raw[2:]
            state["initial"] = sha256(changed).hexdigest()
            with self.subTest(word=bad), self.assertRaisesRegex(ValueError, error):
                checker.verify(changed, state, gram, 4, 7)

    def test_gram_both_triangles_diagonal_and_denominator(self):
        raw, state, gram = toy()
        for i, j in ((0, 0), (0, 3), (3, 0)):
            bad = deepcopy(gram)
            bad["gram"][i][j] += 1
            with self.assertRaisesRegex(ValueError, "wrong Gram entry"):
                checker.verify(raw, state, bad, 4, 7)
        for bad in (dict(gram, d=0), dict(gram, d=True), dict(gram, d=gram["d"] + 1),
                    dict(gram, root="f"*64), dict(gram, gram=gram["gram"][:-1])):
            with self.assertRaises(ValueError):
                checker.verify(raw, state, bad, 4, 7)
        gram["gram"][1][0] = True
        with self.assertRaisesRegex(ValueError, "invalid Gram matrix"):
            checker.verify(raw, state, gram, 4, 7)


class InputTests(unittest.TestCase):
    def test_selected_order_split_inside_words_and_digest_pin(self):
        here = Path(__file__).resolve().parent
        for use_spans in (True, False):
            with tempfile.TemporaryDirectory(dir=here) as tmp:
                root = Path(tmp)
                digest, expected = fake_checkpoint(root, spans=use_spans)
                with self.assertRaisesRegex(ValueError, "manifest SHA"):
                    checker.read_selected(root)
                with patch.object(checker, "MANIFEST_SHA", digest):
                    self.assertEqual(checker.read_selected(root), expected)
                    path = root / ("s2.bin" if use_spans else "s0.bin")
                    path.write_bytes(path.read_bytes()[:-1])
                    with self.assertRaisesRegex(ValueError, "short read"):
                        checker.read_selected(root)

    def test_full_size_cli_orthogonality_identity(self):
        # For a constant W, 36 copies of the 64-column Walsh block give
        # centered Gram 9 * (I - J/64). No dense input tensor is materialized.
        here = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            root = Path(tmp)
            digest, raw = fake_checkpoint(root, distinct=False)
            expected = sha256(raw).hexdigest()
            active = payload((8192 * (-1)**bin(i & c).count("1")) % 65536
                             for i in range(64) for c in range(2304))
            state = {"initial": expected, "active": {"sha": sha256(active).hexdigest()},
                     "inverse": {"sha": expected}, "exact": {"base_num": "0", "deviation_num": "0"}}
            gram = {"root": expected, "d": 64,
                    "gram": [[567 if i == j else -9 for j in range(64)] for i in range(64)]}
            initial_path, gram_path = root / "initial.json", root / "gram.json"
            initial_path.write_text(json.dumps(state), encoding="utf-8")
            gram_path.write_text(json.dumps(gram), encoding="utf-8")
            stdout = io.StringIO()
            with patch.object(checker, "MANIFEST_SHA", digest), patch.dict(os.environ, MODEL=tmp), \
                    patch.object(sys, "argv", ["independent.py", str(initial_path), str(gram_path)]), \
                    redirect_stdout(stdout):
                self.assertEqual(checker.main(), 0)
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["words"], 147456)
            self.assertEqual(report["gram_entries"], 4096)
            self.assertTrue(report["verified"])


if __name__ == "__main__":
    unittest.main()
