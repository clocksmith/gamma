"""Independent scalar checks and a second full enumeration by integer significands."""
from hashlib import sha256
import struct
import unittest
import numpy as np

import verify_half as check


def to_units(code):
    e, fraction = code >> 10, code & 1023
    return (1024 | fraction) * 2**(e - 1) if e else fraction


def scalar_rank(value):
    """Retain eleven significant bits, round discarded bits to nearest even."""
    a = abs(value)
    drop = max(0, a.bit_length() - 11)
    denom = 1 << drop
    high, low = divmod(a, denom)
    if (low << 1) + (high & 1) > denom:
        high += 1
    code = high + (drop << 10)
    return ~code if value < 0 else code


def scalar_word(rank):
    return (0x8000 | ~rank) if rank < 0 else rank


def second_pass():
    """Generate the source grid directly. Use signed source positions as
    offsets, and round sums by quantizing to the spacing of their binade.
    No FP16 arithmetic, floating conversion or saved table is involved.
    """
    mags = np.array([i for i in range(0x7C00)
                     if i % (1 << max(0, (i.bit_length() - 8 if i < 1024 else 3))) == 0],
                    dtype=np.int64)
    n = len(mags)
    positive = np.array([to_units(int(m)) for m in mags], dtype=np.int64)
    xs = np.concatenate((-positive[::-1], positive))
    position = np.arange(-n, n, dtype=np.int64)
    powers = np.array([1 << k for k in range(11, 40)], dtype=np.int64)
    hashes = [sha256(), sha256()]
    offending = {}
    for start in range(0, 0x3401, 19):
        ds = np.arange(start, min(start + 19, 0x3401), dtype=np.int64)
        inc = np.array([to_units(int(d)) for d in ds], dtype=np.int64)
        summed = inc[:, None] + xs
        a = np.abs(summed)
        drop = np.searchsorted(powers, a, side="right")
        spacing = 1 << drop
        high, low = np.divmod(a, spacing)
        mag = high + ((2 * low + (high & 1)) > spacing) + (drop << 10)
        rank = np.where(summed < 0, ~mag, mag)
        fence = ds[:, None] + position
        raw = np.where(position < 0, np.minimum(rank, fence), np.maximum(rank, fence))
        if start == 0:
            raw[0] = np.concatenate((~mags[::-1], mags))
        failures = np.diff(raw, axis=1) <= 0
        for d, count in zip(ds, failures.sum(axis=1)):
            if count:
                offending[int(d)] = int(count)
        fixed = raw.copy()
        fixed[:, n+1:] = np.maximum(raw[:, n+1:], raw[:, n:-1] + 1)
        if np.any(np.diff(fixed, axis=1) <= 0):
            raise AssertionError("non-increasing final map")
        for h, r in zip(hashes, (raw, fixed)):
            codes = np.where(r < 0, (~r) | 0x8000, r)
            h.update(codes.astype("<u2").tobytes())
    return tuple(h.hexdigest() for h in hashes), offending


class IntegerTests(unittest.TestCase):
    def test_alphabet_and_signed_byte_order(self):
        mags, source, info = check.alphabet()
        self.assertEqual((len(mags), len(source)), (4352, 8704))
        self.assertEqual(info["finite_half_conversions"], 0x4780)
        self.assertEqual(check.bf16_magnitude(0x3300), 0)
        self.assertEqual(check.bf16_magnitude(0x3301), 1)
        self.assertEqual(check.bf16_magnitude(0x477F), 0x7BF8)
        self.assertEqual(check.bf16_magnitude(0x4780), 0x7C00)
        self.assertEqual(source[4351:4353].tobytes(), b"\x00\x80\x00\x00")
        self.assertEqual(source[:1].tobytes(), b"\xf8\xfb")
        self.assertEqual(source[-1:].tobytes(), b"\xf8\x7b")

    def test_every_rounding_boundary(self):
        samples = set()
        for k in range(0x7C00):
            low, high = to_units(k), to_units(k + 1)
            for x in ((low + high) // 2, (low + high) // 2 + 1, low):
                if scalar_rank(x) < 0x7C00:
                    samples.add(x)
                    samples.add(-x)
            self.assertEqual(check.round_ratio(low + high, 2), k + (k % 2))
        xs = np.array(sorted(samples), dtype=np.int64)
        expected = np.array([scalar_rank(int(x)) for x in xs], dtype=np.int64)
        np.testing.assert_array_equal(check.rounded_rank(xs), expected)
        np.testing.assert_array_equal(check.as_ranks(check.words(expected)), expected)

    def test_selected_rows_scalar_little_endian(self):
        mags, _, _ = check.alphabet()
        deltas = np.array([0, 1, 255, 257, 1024, 0x605, 0x6ff, 0x701, 0x1fff, 0x3400])
        q, p, f = check.branch_ranks(mags, deltas)
        for row, raw_d in enumerate(deltas):
            d = int(raw_d)
            plus, minus, raised = [], [], []
            for i, m in enumerate(mags):
                x, y = to_units(int(m)), to_units(d)
                plus.append(max(scalar_rank(x + y), d + i))
                minus.append(min(scalar_rank(y - x), d - 1 - i))
                raised.append(max(plus[i], plus[i-1] + 1) if i else plus[i])
            for predicted, ref in ((p[row], plus), (f[row], raised)):
                expected = b"".join(struct.pack("<H", scalar_word(r))
                                    for r in minus[::-1] + ref)
                actual = check.words(np.r_[q[row, ::-1], predicted]).tobytes()
                self.assertEqual(actual, expected)

    def test_full_second_pass(self):
        hashes, failures = second_pass()
        self.assertEqual(hashes, (
            "ae41f6dd43423eaabdc1700bb38becdcd14ccfd9ed790b74c3b50359c5de6092",
            "b9665eaca0e0cc969fcf9787faf64672f2e0d2ccd6f11828d68df69355ea894c",
        ))
        self.assertEqual(failures, {0x0605 + 2*i: i // 2 + 1 for i in range(126)})


if __name__ == "__main__":
    unittest.main()
