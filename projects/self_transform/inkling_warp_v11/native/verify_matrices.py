#!/usr/bin/env python3
"""Stream an independent audit. Requires verify_half.py alongside this file.

MODEL=/path/to/model python3 -B verify_matrices.py
Reads local intake.f32, appeal.f32 and release.f32. Writes JSON to stdout.
"""
import os
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "OMP_THREAD_LIMIT",
              "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
              "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"

from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import numpy as np

import verify_half as half

TASKS = ("intake", "appeal", "release")
SITES = (11, 17, 23)
ROWS, COLS, RANK = 2304, 3072, 4
TILE_ROWS = 32
SIGN, INF = half.SIGN, half.INF
MAG = SIGN - 1
# These are only one-dimensional, forward conversion tables.
BF_TO_HALF = np.fromiter((half.bf16_magnitude(m) for m in range(0x4780)), dtype=np.uint16)
ALPHABET = np.unique(BF_TO_HALF)
HALF_VALUES = np.ldexp(half.LATTICE[:-1].astype(np.float64), -24)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_words(bf):
    """Convert little-endian BF16 words to finite half, preserving sign."""
    magnitudes = bf & MAG
    require(np.all(magnitudes < BF_TO_HALF.size), "BF16 value outside finite half alphabet")
    return (BF_TO_HALF[magnitudes] | (bf & SIGN)).astype("<u2", copy=False)


def to_double(words):
    x = HALF_VALUES[words & MAG]
    return np.where((words & SIGN) != 0, -x, x)


def to_half(values):
    """Round binary64 directly to half with integer significands, ties to even."""
    bits = np.asarray(values, dtype=np.float64).view(np.int64)
    exp = (bits >> 52) & 2047
    sig = (bits & ((1 << 52) - 1)) | (1 << 52)
    # Half normals retain 11 significant bits. Half subnormals quantize to
    # multiples of 2**-24. Discarding >=54 bits always gives zero.
    drop = np.clip(1051 - exp, 42, 54)
    bias = (1 << (drop - 1)) - 1 + ((sig >> drop) & 1)
    code = (np.maximum(exp - 1009, 0) << 10) + ((sig + bias) >> drop)
    require(np.all(code < INF), "nonfinite or overflowing binary16 conversion")
    return (code | ((bits >> 48) & SIGN)).astype("<u2")


def install(original, delta_words):
    """Exact injection. Original and rounded delta are half bit patterns."""
    mag = original & MAG
    d = (delta_words & MAG).astype(np.int64)
    require(np.all(d <= half.LAST_D), "rounded shift outside verified range")
    i = np.searchsorted(ALPHABET, mag)
    require(np.all(i < ALPHABET.size) and np.array_equal(ALPHABET[i], mag),
            "source not in verified alphabet")
    # Negative shifts reflect BOTH the input sign and the output sign.
    neg = ((original ^ delta_words) & SIGN) != 0
    x, inc = half.LATTICE[mag], half.LATTICE[d]
    rounded = half.rounded_rank(inc + np.where(neg, -x, x))
    rank = np.where(neg, np.minimum(rounded, d - 1 - i), np.maximum(rounded, d + i))
    # Read only the previous uncorrected P from the same delta row.
    active = (~neg) & (i > 0) & (d != 0)
    prev = i[active] - 1
    prev_sum = inc[active] + half.LATTICE[ALPHABET[prev]]
    prev_p = np.maximum(half.rounded_rank(prev_sum), d[active] + prev)
    rank[active] = np.maximum(rank[active], prev_p + 1)
    require(np.all((rank >= -INF) & (rank < INF)), "installed rank outside finite range")
    out = half.words(rank) ^ (delta_words & SIGN)
    return np.where(d == 0, original, out).astype("<u2", copy=False)


def dense_delta(a, b_rows):
    """Separate multiplication and addition prevent fused operations."""
    out = np.zeros((b_rows.shape[0], a.shape[1]), dtype=np.float64)
    product = np.empty_like(out)
    for k in range(RANK):
        np.multiply(b_rows[:, k, None], a[None, k, :], out=product, dtype=np.float64)
        np.add(out, product, out=out)
    return out


def tile_audit(original, x, shift):
    installed = install(original, to_half(shift))
    # The comparison path keeps the original binary64 shift in BOTH steps.
    ordinary = to_half(x + shift)
    restored = to_half(to_double(ordinary) - shift)
    changed = int(np.count_nonzero(restored != original))
    residual = (to_double(installed) - x) - shift
    numerator = float(np.sum(residual * residual, dtype=np.float64))
    denominator = float(np.sum(shift * shift, dtype=np.float64))
    return installed, changed, numerator, denominator


def load_factors(path, rows, cols):
    n = RANK * (rows + cols)
    require(path.stat().st_size == 4 * len(SITES) * n, f"{path.name}: wrong byte length")
    data = np.fromfile(path, dtype="<f4").astype(np.float64).reshape(len(SITES), n)
    require(np.all(np.isfinite(data)), f"{path.name}: nonfinite factors")
    return {site: (v[:RANK*cols].reshape(RANK, cols), v[RANK*cols:].reshape(rows, RANK))
            for site, v in zip(SITES, data)}


def number(x):
    if type(x) is str and x.isascii() and x.isdecimal():
        x = int(x)
    require(type(x) is int and x >= 0, "invalid shard index, size or offset")
    return x


def tensor_tiles(root, manifest, site, rows, cols, tile_rows):
    name = f"model.layers.{site}.self_attn.o_proj.linear.weight"
    meta = manifest["tensors"][name]
    require(meta["shape"] == [rows, cols] and meta["dtype"] == "BF16" and
            number(meta["size"]) == 2 * rows * cols, f"{name}: unexpected tensor format")
    spans = meta.get("spans") or [meta]
    require(type(spans) is list and sum(number(s["size"]) for s in spans) == 2 * rows * cols,
            f"{name}: span sizes disagree")
    capacity = 2 * tile_rows * cols
    buf = bytearray()
    for span in spans:
        shard = number(span.get("shardIndex", span.get("shard")))
        path = root / manifest["shards"][shard]["filename"]
        offset, left = number(span["offset"]), number(span["size"])
        with path.open("rb") as fp:
            fp.seek(offset)
            while left:
                count = min(capacity - len(buf), left)
                data = fp.read(count)
                require(len(data) == count, f"{name}: truncated shard")
                buf.extend(data)
                left -= count
                if len(buf) == capacity:
                    yield bytes(buf)
                    buf.clear()
    if buf:
        yield bytes(buf)


def audit(root, cwd, rows=ROWS, cols=COLS, tile_rows=TILE_ROWS):
    require(tile_rows > 0 and rows > 0 and cols > 0, "invalid dimensions")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    factors = {task: load_factors(cwd / (task + ".f32"), rows, cols) for task in TASKS}
    results = {}
    for site in SITES:
        bf_hash, fp_hash = sha256(), sha256()
        installed_hash = {t: sha256() for t in TASKS}
        drift = {t: 0 for t in TASKS}
        error, power = {t: [] for t in TASKS}, {t: [] for t in TASKS}
        start = 0
        for raw in tensor_tiles(root, manifest, site, rows, cols, tile_rows):
            bf_hash.update(raw)
            original = source_words(np.frombuffer(raw, dtype="<u2").reshape(-1, cols))
            fp_hash.update(original.tobytes(order="C"))
            x = to_double(original)
            stop = start + original.shape[0]
            for task in TASKS:
                a, b = factors[task][site]
                shift = dense_delta(a, b[start:stop])
                installed, changed, residual, squared = tile_audit(original, x, shift)
                installed_hash[task].update(installed.tobytes(order="C"))
                drift[task] += changed
                error[task].append(residual)
                power[task].append(squared)
            start = stop
        require(start == rows, "row count mismatch")
        for task in TASKS:
            denom = math.fsum(power[task])
            results[task, site] = {
                "task": task, "site": site,
                "bf16_sha": bf_hash.hexdigest(), "fp16_sha": fp_hash.hexdigest(),
                "installed_sha": installed_hash[task].hexdigest(),
                "ordinary_drift": drift[task],
                "relative_error": math.sqrt(math.fsum(error[task]) / denom) if denom else None,
            }
    return [results[t, s] for t in TASKS for s in SITES]


def main():
    try:
        out = audit(Path(os.environ["MODEL"]), Path.cwd())
        print(json.dumps(out, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ArithmeticError, ValueError, IndexError, KeyError, TypeError) as exc:
        print(f"verify_matrices.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
