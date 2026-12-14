#!/usr/bin/env python3
"""Exact, read-only fold audit. Run MODEL=... python3 independent.py initial.json gram.json."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from operator import mul
import os
from pathlib import Path
import struct
import sys


MANIFEST_SHA = "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
SHAPE = (200058, 2304)
ROWS = (*range(32, 58), *range(64, 90), *range(15, 25), 10, 14)
SCALE = 1 << 133


def require(ok, why):
    if not ok:
        raise ValueError(why)


def decode(raw):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), "duplicate JSON key")
        return obj

    def invalid(value):
        raise ValueError(f"nonfinite number {value}")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def natural(value):
    require(type(value) is int and value >= 0, "invalid span metadata")
    return value


def read_selected(root):
    raw = (root / "manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == MANIFEST_SHA, "manifest SHA-256 mismatch")
    doc = decode(raw)
    meta = doc["tensors"]["lm_head.weight"]
    stride = 2 * SHAPE[1]
    require(meta["dtype"] == "BF16" and meta["shape"] == list(SHAPE)
            and natural(meta["size"]) == SHAPE[0] * stride, "wrong lm_head.weight format")
    pieces = []
    end = 0
    for span in meta.get("spans") or [meta]:
        shard = natural(span.get("shardIndex", span.get("shard")))
        filename = doc["shards"][shard]["filename"]
        begin, end = end, end + natural(span["size"])
        pieces.append((begin, end, root / filename, natural(span["offset"])))
    require(end == meta["size"], "span lengths do not match tensor size")

    # Open shards lazily and use unbuffered reads limited to the chosen rows.
    out = bytearray()
    handles = {}
    with ExitStack() as files:
        for index in ROWS:
            start = index * stride
            for lo, hi, path, offset in pieces:
                left, right = max(start, lo), min(start + stride, hi)
                if left >= right:
                    continue
                if path not in handles:
                    handles[path] = files.enter_context(path.open("rb", buffering=0))
                stream = handles[path]
                stream.seek(offset + left - lo)
                chunk = stream.read(right - left)
                require(len(chunk) == right - left, "short read in selected row")
                out.extend(chunk)
    require(len(out) == len(ROWS) * stride, "wrong selected byte count")
    return bytes(out)


def scaled_bf16(word):
    """Exact W * 2**133 from a finite raw BF16 word, including subnormals."""
    exp, frac = divmod(word & 0x7fff, 128)
    require(exp != 255, "nonfinite BF16 input")
    magnitude = (128 + frac) << (exp - 1) if exp else frac
    return -magnitude if word & 0x8000 else magnitude


def signed16(value):
    return ((value + 32768) & 65535) - 32768


def audit_states(raw, initial, n, width):
    require(len(raw) == 2 * n * width, "wrong row payload length")
    root = sha256(raw).hexdigest()
    require(root == initial["initial"], "initial SHA-256 mismatch")
    active, inverse = sha256(), sha256()
    xsum, zsum = [0] * width, [0] * width
    xx = zz = 0
    residual = []
    for i in range(n):
        target = bytearray(2 * width)
        drow = []
        for c in range(width):
            word = struct.unpack_from("<H", raw, 2 * (i * width + c))[0]
            x = scaled_bf16(word)
            z = signed16(2 * (word & 0x7fff) + (word >> 15) - 30720)
            require(-32768 <= z - 16384 and z + 16384 <= 32767,
                    f"int16 range violation at ({i},{c})")
            sign = 1 - 2 * ((i & c).bit_count() & 1)
            struct.pack_into("<h", target, 2 * c, z + 8192 * sign)
            xsum[c] += x
            zsum[c] += z
            xx += x * x
            zz += z * z
            drow.append(sign * (SCALE // 16) - x)
        active.update(target)
        residual.append(drow)

        # Recover directly from the serialized active row and its coordinates.
        recovered = bytearray(2 * width)
        for c, (installed,) in enumerate(struct.iter_unpack("<h", target)):
            adjustment = -8192 if (i & c).bit_count() % 2 else 8192
            code = (installed - adjustment + 30720) & 0xffff
            word = ((code & 1) << 15) | (code >> 1)
            struct.pack_into("<H", recovered, 2 * c, word)
        require(recovered == raw[2*i*width:2*(i+1)*width], "bytewise inverse mismatch")
        inverse.update(recovered)

    require(active.hexdigest() == initial["active"]["sha"], "active SHA-256 mismatch")
    require(inverse.hexdigest() == initial["inverse"]["sha"] == root, "inverse SHA-256 mismatch")
    # n * sum_i (a_i - mean(a))^2 = n * sum_i a_i^2 - (sum_i a_i)^2.
    base = n * xx - sum(x*x for x in xsum)
    deviation = n * zz - sum(z*z for z in zsum)
    require(initial["exact"]["base_num"] == str(base), "wrong base_num")
    require(initial["exact"]["deviation_num"] == str(deviation), "wrong deviation_num")
    return residual, {"initial": root, "active": active.hexdigest(), "inverse": inverse.hexdigest(),
                      "base_num": str(base), "deviation_num": str(deviation)}


def audit_gram(residual, gram, root):
    """Double-center the uncentered integer dot products instead of rounding means."""
    n = len(residual)
    require(gram["root"] == root, "Gram root mismatch")
    d, table = gram["d"], gram["gram"]
    require(type(d) is int and d > 0, "invalid Gram denominator")
    require(type(table) is list and len(table) == n and
            all(type(row) is list and len(row) == n and all(type(a) is int for a in row)
                for row in table), "invalid Gram matrix")
    # D = (C/16 - W) * SCALE, G = D D^T. The desired matrix is
    # (I - J/n) G (I - J/n) / SCALE^2, where J is the all-ones matrix.
    g = [[0] * n for _ in range(n)]
    for i, x in enumerate(residual):
        for j in range(i + 1):
            g[i][j] = g[j][i] = sum(map(mul, x, residual[j]))
    sums = [sum(row) for row in g]
    grand = sum(sums)
    divisor = (n * SCALE)**2
    for i, row in enumerate(g):
        for j, dot in enumerate(row):
            numerator = n*n*dot - n*(sums[i] + sums[j]) + grand
            require(table[i][j] * divisor == d * numerator, f"wrong Gram entry ({i},{j})")


def verify(raw, initial, gram, n=len(ROWS), width=SHAPE[1]):
    residual, report = audit_states(raw, initial, n, width)
    audit_gram(residual, gram, report["initial"])
    return {"verified": True, "rows": n, "columns": width, "words": n*width,
            "gram_entries": n*n, **report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("initial", type=Path)
    parser.add_argument("gram", type=Path)
    args = parser.parse_args()
    try:
        initial, gram = decode(args.initial.read_bytes()), decode(args.gram.read_bytes())
        report = verify(read_selected(Path(os.environ["MODEL"])), initial, gram)
        print(json.dumps(report, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, ArithmeticError, KeyError, IndexError, TypeError,
            RecursionError, struct.error) as exc:
        print(f"independent.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
