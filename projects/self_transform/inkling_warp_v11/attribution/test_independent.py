"""Synthetic attribution checks. Run with python3 -B -m unittest -v."""
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import independent as judge


TASKS = ("intake", "appeal", "release")
ARMS = ("continued", "schedule", "svd", "both")


def synthetic():
    train = {name: [] for name in TASKS}
    fits = []
    for t, name in enumerate(TASKS):
        for i in range(8):
            uid = f"train-{name}-{i}"
            positive = i % 2 == (i // 2) % 2
            train[name].append(dict(id=uid, pair=i // 2, flags="A B", matches=[[name, i]],
                                    gold="YES" if positive else "NO"))
            for arm_index, arm in enumerate(ARMS):
                for step in (0, 3, 25):
                    center = 2 * t - 1 + arm_index / 4
                    gap = (step - 3) / 8
                    fits.append(dict(id=uid, arm=arm, step=step,
                                     margin=center + (gap if positive else -gap)))
    return train, fits


def decimal_reference(pairs):
    """Solve for a multiplicative odds factor in 65-digit decimal arithmetic."""
    with localcontext() as ctx:
        ctx.prec = 65
        pairs = [(Decimal(p), Decimal(n)) for p, n in pairs]
        odds = [x.exp() for pair in pairs for x in pair]
        low, high = Decimal(0), 1 / min(odds)
        for _ in range(270):
            a = (low + high) / 2
            expected = sum(a * r / (1 + a * r) for r in odds)
            if expected < 4:
                low = a
            else:
                high = a
        b = ((low + high) / 2).ln()

        def ce(offset):
            return sum((1 + (-p - offset).exp()).ln() + (1 + (n + offset).exp()).ln()
                       for p, n in pairs) / 8

        raw, adjusted = ce(0), ce(b)
        gap = sum((1 + ((n - p) / 2).exp()).ln() for p, n in pairs) / 4
        return dict(offset=float(b), loss=float(raw), gap=float(gap),
                    centers=float(adjusted - gap), shared=float(raw - adjusted))


class AlgebraTests(unittest.TestCase):
    def test_all_tied_and_pure_shared(self):
        for magnitude in (0, 7.25, -7.25, 900):
            out = judge.verify([(magnitude, magnitude)] * 4)
            self.assertEqual(out["offset"], -magnitude)
            self.assertEqual(out["gap"], math.log(2))
            self.assertEqual(out["centers"], 0)
            self.assertAlmostEqual(out["shared"], out["loss"] - math.log(2), places=13)

    def test_inconsistent_centers_and_zero_offset(self):
        out = judge.verify([(4, 2), (-2, -4)] * 2)
        self.assertEqual(out["offset"], 0)
        self.assertAlmostEqual(out["gap"], math.log1p(math.exp(-1)), places=14)
        self.assertGreater(out["centers"], 0)
        self.assertEqual(out["shared"], 0)

    def test_label_orientation_changes_gap_only_at_fixed_scores(self):
        pairs = [(4, -2), (2, -1), (3, 0), (9, -3)]
        a = judge.verify(pairs)
        b = judge.verify([(n, p) for p, n in pairs])
        self.assertEqual(a["offset"], b["offset"])
        self.assertLess(a["gap"], b["gap"])
        self.assertAlmostEqual(a["shared"], b["shared"], places=13)
        self.assertAlmostEqual(a["centers"], b["centers"], places=13)

    def test_saturated_asymmetric_tails(self):
        # Four equally near positives oppose three equally near negatives.
        # The distant fourth negative has negligible influence on b.
        pairs = [(1000, -1000)] * 3 + [(1000, -3000)]
        self.assertEqual(sum(math.tanh(m / 2) for p in pairs for m in p), 0)
        out = judge.verify(pairs)
        self.assertAlmostEqual(out["offset"], math.log(4 / 3) / 2, places=12)
        self.assertTrue(all(math.isfinite(x) for x in out.values()))

    def test_against_decimal_reference_and_both_shifts(self):
        rng = random.Random(334)
        for _ in range(16):
            pairs = [(rng.uniform(-9, 9), rng.uniform(-9, 9)) for i in range(4)]
            truth = decimal_reference(pairs)
            out = judge.verify(pairs)
            self.assertEqual(set(out), set(truth))
            for key in out:
                self.assertAlmostEqual(out[key], truth[key], places=12)
            for delta in (-7.25, 7.25):
                shifted = judge.split_loss([(p + delta, n + delta) for p, n in pairs])
                self.assertAlmostEqual(shifted["offset"], truth["offset"] - delta, places=12)
                for field in ("gap", "centers"):
                    self.assertAlmostEqual(shifted[field], truth[field], places=12)
                self.assertAlmostEqual(shifted["loss"] - shifted["shared"],
                                       truth["loss"] - truth["shared"], places=12)

    def test_change_in_gap_with_unchanged_order(self):
        a = judge.verify([(1, -1)] * 4)
        b = judge.verify([(3, -3)] * 4)
        self.assertGreater(a["gap"], b["gap"])
        for out in (a, b):
            self.assertEqual(out["centers"], 0)
            self.assertEqual(out["shared"], 0)


class InterfaceTests(unittest.TestCase):
    def test_all_36_blocks_and_order_independence(self):
        train, fits = synthetic()
        self.assertEqual(len(fits), 288)
        report = judge.evaluate(train, fits)
        self.assertEqual(set(report), set(ARMS))
        for j, arm in enumerate(ARMS):
            self.assertEqual(set(report[arm]), {"0", "3", "25"})
            for step in (0, 3, 25):
                self.assertEqual(set(report[arm][str(step)]), set(TASKS))
                for t, name in enumerate(TASKS):
                    out = report[arm][str(step)][name]
                    self.assertEqual(set(out), {"offset", "loss", "gap", "centers", "shared"})
                    self.assertAlmostEqual(out["offset"], -(2 * t - 1 + j / 4), places=13)
                    self.assertAlmostEqual(out["gap"], math.log1p(math.exp((3 - step) / 8)), places=13)
                    self.assertAlmostEqual(out["centers"], 0, places=13)
        rng = random.Random(910)
        for records in [*train.values(), fits]:
            rng.shuffle(records)
        self.assertEqual(judge.evaluate(train, fits), report)

    def test_invalid_logits(self):
        train, fits = synthetic()
        for bad in (fits[1:], fits[:-1], fits + fits[:1], [fits[-1]] + fits[1:], fits + [None]):
            with self.assertRaises(ValueError):
                judge.evaluate(train, bad)
        for patch in (dict(id="bogus"), dict(id=[]), dict(step=False), dict(step=3.0),
                      dict(step=1), dict(arm="invalid"), dict(margin=True), dict(margin="1"),
                      dict(margin=math.inf), dict(margin=-math.inf), dict(margin=math.nan),
                      dict(margin=10**400), dict(extra=1)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                judge.evaluate(train, [dict(fits[0], **patch)] + fits[1:])

    def test_invalid_training_records(self):
        for patch in (dict(pair=True), dict(pair=-1), dict(gold="NO"), dict(gold="wrong"),
                      dict(id="train-intake-1"), dict(id="other"), dict(matches=[]),
                      dict(flags=None), dict(extra=0)):
            train, fits = synthetic()
            train["intake"][0].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                judge.evaluate(train, fits)
        train, fits = synthetic()
        del train["release"]
        with self.assertRaises(ValueError):
            judge.evaluate(train, fits)

    def test_exact_cli(self):
        here = Path(__file__).resolve().parent
        train, fits = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            data, rows = Path(tmp, "train.json"), Path(tmp, "fits.jsonl")
            data.write_text(json.dumps(train), encoding="utf-8")
            rows.write_text("".join(json.dumps(r) + "\n" for r in fits), encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "independent.py", data, rows],
                                      text=True, capture_output=True, check=False)

            expected = json.dumps(judge.evaluate(train, fits), sort_keys=True,
                                  separators=(",", ":"), allow_nan=False) + "\n"
            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(good.stdout, expected)
            for broken in ("\n", "{}", "NaN", '{"id":0,"id":1}', "{",
                           '{"id":"train-intake-0","arm":"svd","step":3,"margin":1e999}'):
                rows.write_text(broken, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()
