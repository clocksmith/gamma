#!/usr/bin/env python3
"""Exhaustive, integer-only check of the two FP16 maps. No table is saved."""
from bisect import bisect_right
from hashlib import sha256
import json
import numpy as np


INF = 0x7C00
SIGN = 0x8000
LAST_D = 0x3400


def require(ok, why):
    if not ok:
        raise ValueError(why)


def units(mag):
    """Unsigned half lattice value in multiples of 2**-24.

    Index 0x7c00 is a virtual next finite neighbor at 65536 for rounding.
    """
    exponent, tail = divmod(mag, 1024)
    return tail if exponent == 0 else (1024 + tail) << (exponent - 1)


GRID = tuple(units(i) for i in range(INF + 1))
LATTICE = np.array(GRID, dtype=np.int64)
# Compare twice the exact integer magnitude to twice each midpoint. A tie
# whose lower code is odd goes up, so move its comparison boundary down 1.
BOUNDARIES = LATTICE[:-1] + LATTICE[1:] - (np.arange(INF, dtype=np.int64) & 1)


def round_ratio(numerator, denominator):
    """Independent scalar nearest-even conversion of nonnegative rational units."""
    lo = bisect_right(GRID, numerator // denominator) - 1
    if lo >= INF:
        return INF
    down = numerator - GRID[lo] * denominator
    up = GRID[lo + 1] * denominator - numerator
    return lo + int(up < down or (up == down and lo % 2 == 1))


def bf16_magnitude(bits):
    exponent, tail = divmod(bits, 128)
    require(0 <= bits < 0x7F80, "expected a nonnegative finite BF16 word")
    sig = tail + (128 if exponent else 0)
    power = max(1, exponent) - 110  # exponent - 127 - 7 + 24
    return round_ratio(sig << max(0, power), 1 << max(0, -power))


def alphabet():
    all_codes = [bf16_magnitude(i) for i in range(0x7F80)]
    finite = [m for m in all_codes if m != INF]
    unique = sorted(set(finite))
    # Below one half normal, the BF16 grid first spans all integer units,
    # then every second, then every fourth. Normal half words are 8 apart.
    expected = [*range(256), *range(256, 512, 2), *range(512, 1024, 4),
                *range(1024, INF, 8)]
    require(unique == expected, "starting alphabet differs from direct grid derivation")
    magnitudes = np.array(unique, dtype=np.int64)
    source = np.concatenate((magnitudes[::-1] | SIGN, magnitudes)).astype("<u2")
    return magnitudes, source, {
        "finite_nonnegative_bf16_words": len(all_codes),
        "finite_half_conversions": len(finite),
        "overflow_conversions": len(all_codes) - len(finite),
        "positive_magnitudes_including_zero": len(unique),
        "largest_magnitude_word": hex(unique[-1]),
        "magnitude_sha256": sha256(magnitudes.astype("<u2").tobytes()).hexdigest(),
        "source_words": int(source.size),
        "source_sha256": sha256(source.tobytes()).hexdigest(),
    }


def rounded_rank(exact):
    magnitude = np.searchsorted(BOUNDARIES, 2 * np.abs(exact), side="left")
    require(np.all(magnitude < INF), "sum rounded outside finite half")
    return np.where(exact < 0, -1 - magnitude, magnitude)


def words(ranks):
    return np.where(ranks < 0, 0x7FFF - ranks, ranks).astype("<u2")


def as_ranks(raw):
    raw = raw.astype(np.int64)
    return np.where(raw >= SIGN, 0x7FFF - raw, raw)


def branch_ranks(mags, ds):
    """Rows are nonnegative deltas, columns are increasing source magnitude."""
    d = ds[:, None]
    i = np.arange(mags.size, dtype=np.int64)
    p = np.maximum(rounded_rank(LATTICE[d] + LATTICE[mags]), d + i)
    q = np.minimum(rounded_rank(LATTICE[d] - LATTICE[mags]), d - 1 - i)
    p[ds == 0] = mags
    q[ds == 0] = -1 - mags
    raised = p.copy()
    # This is a single simultaneous step from the ORIGINAL neighbors.
    raised[:, 1:] = np.maximum(p[:, 1:], p[:, :-1] + 1)
    return q, p, raised


class Stream:
    def __init__(self):
        self.digest = sha256()
        self.stats = dict(violating_rows=0, violating_adjacencies=0, ties=0, descents=0,
                          negative_branch_violations=0, zero_join_violations=0,
                          positive_branch_violations=0, first_violation=None)

    def append(self, ds, q, p, source):
        ranks = np.concatenate((q[:, ::-1], p), axis=1)
        require(np.all((ranks >= -INF) & (ranks < INF)), "nonfinite mapped rank")
        out = words(ranks)
        require(np.array_equal(as_ranks(out), ranks), "rank encoding failed")
        if ds[0] == 0:
            require(np.array_equal(out[0], source), "identity at +0 failed")
        self.digest.update(out.tobytes(order="C"))
        differences = np.diff(ranks, axis=1)
        bad = differences <= 0
        n = p.shape[1]
        stat = self.stats
        stat["violating_rows"] += int(np.count_nonzero(bad.any(axis=1)))
        stat["violating_adjacencies"] += int(np.count_nonzero(bad))
        stat["ties"] += int(np.count_nonzero(differences == 0))
        stat["descents"] += int(np.count_nonzero(differences < 0))
        stat["negative_branch_violations"] += int(np.count_nonzero(bad[:, :n - 1]))
        stat["zero_join_violations"] += int(np.count_nonzero(bad[:, n - 1]))
        stat["positive_branch_violations"] += int(np.count_nonzero(bad[:, n:]))
        if stat["first_violation"] is None and bad.any():
            row, i = np.unravel_index(np.argmax(bad), bad.shape)
            stat["first_violation"] = {
                "d": hex(int(ds[row])),
                "source": [hex(int(x)) for x in source[i:i+2]],
                "mapped": [hex(int(x)) for x in out[row, i:i+2]],
            }

        # Negative d has the reflected source order AND reflected output sign.
        # rank(-y) = -1-rank(y), so its differences must be the reverse.
        reflected = out[:, ::-1] ^ SIGN
        mirrored = as_ranks(reflected)
        require(np.array_equal(mirrored, -1 - ranks[:, ::-1]), "sign reflection mismatch")
        require(np.array_equal(np.diff(mirrored, axis=1), differences[:, ::-1]),
                "reflected adjacent differences differ")
        if ds[0] == 0:
            require(np.array_equal(reflected[0], source), "identity at -0 failed")

    def report(self):
        return {**self.stats, "sha256": self.digest.hexdigest()}


def verify(batch=32):
    mags, source, info = alphabet()
    original, final = Stream(), Stream()
    changed = largest = 0
    for start in range(0, LAST_D + 1, batch):
        ds = np.arange(start, min(start + batch, LAST_D + 1), dtype=np.int64)
        q, p, raised = branch_ranks(mags, ds)
        changed += int(np.count_nonzero(p != raised))
        largest = max(largest, int((raised - p).max()))
        original.append(ds, q, p, source)
        final.append(ds, q, raised, source)
    require(final.stats["violating_adjacencies"] == 0, "final map is not strictly increasing")
    return {
        "alphabet": info,
        "nonnegative_delta_words": LAST_D + 1,
        "mapped_words_per_digest": (LAST_D + 1) * int(source.size),
        "adjacencies_per_digest": (LAST_D + 1) * (int(source.size) - 1),
        "original": original.report(),
        "final": final.report(),
        "changed_words": changed,
        "max_rank_increase": largest,
        "finite_range_verified": True,
        "both_zero_identities_verified": True,
        "negative_delta_reflection_verified": True,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
