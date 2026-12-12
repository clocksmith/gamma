"""Synthetic regression tests. Run python3 -B judge/test_score.py"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import score


def sample():
    events = []
    preds = {"live": [], "first": [], "second": []}
    for i, user in enumerate(range(943, 300, -1)):
        n = 5 if i % 2 else 12
        events.append({"user": user, "items": list(range(n + 15)), "y": [5] * 15 + [2] * n})
        for name, x, y in (("live", 2, 3), ("first", 3, 3), ("second", 4, 4)):
            preds[name].append({"user": user, "p5": [x] * n, "p15": [y] * n})
    return events, preds


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.events, self.preds = sample()

    def evaluate(self):
        return score.score(self.events, self.preds)

    def test_cli(self):
        here = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp) / f"{name}.json" for name in ("events", "predictions", "result")]
            for path, data in zip(paths, (self.events, self.preds)):
                path.write_text(json.dumps(data))
            cmd = [sys.executable, "-B", str(here / "score.py"), *paths]
            subprocess.run(cmd, check=True)
            r = json.loads(paths[2].read_text())
            self.assertTrue(r["passed"])
            self.assertEqual(r["arms"]["live"], {"loss": .5, "mse5": 0, "mse15": 1})
            self.assertEqual(r["paired"]["first"]["relative_reduction"], .5)
            self.assertEqual(r["paired"]["second"]["lower_bound"], 3.5)
            self.assertEqual(r["bootstrap"]["lower_quantile"], .025)
            self.assertEqual([q["n_users"] for q in r["quarters"]], [161, 161, 161, 160])
            paths[2].unlink()
            paths[1].write_text('{"live": [], "live": []}')
            bad = subprocess.run(cmd, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("duplicate JSON key", bad.stderr)
            self.assertFalse(paths[2].exists())

    def test_user_weighting_and_order(self):
        self.preds["live"][0]["p5"] = [3] * 12
        r = self.evaluate()
        self.assertAlmostEqual(r["arms"]["live"]["mse5"], 1 / 643)
        self.assertAlmostEqual(r["quarters"][0]["arms"]["live"]["mse5"], 1 / 161)
        self.assertEqual(r["quarters"][1]["arms"]["live"]["mse5"], 0)

    def test_direct_bootstrap(self):
        d = np.random.default_rng(17).normal(size=(643, 2))
        rng = np.random.Generator(np.random.PCG64(20261212))
        samples = []
        for _ in range(200):
            starts = rng.integers(643, size=(100, 26))
            idx = (starts[:, :, None] + np.arange(25)).reshape(100, -1)[:, :643] % 643
            samples.append(d[idx].mean(axis=1))
        expected = np.quantile(np.concatenate(samples), .025, axis=0)
        np.testing.assert_allclose(score.lower_bounds(d), expected, rtol=1e-12, atol=1e-14)

    def test_one_support_worse(self):
        for row in self.preds["first"]:
            row["p5"] = [4] * len(row["p5"])
            row["p15"] = [2] * len(row["p15"])
        r = self.evaluate()
        self.assertFalse(r["passed"])
        self.assertTrue(r["paired"]["second"]["passed"])
        self.assertEqual([k for k, v in r["paired"]["first"]["checks"].items() if not v],
                         ["mse15_not_worse"])

    def test_exact_threshold(self):
        for i, (base, live) in enumerate(zip(self.preds["first"], self.preds["live"])):
            for key in ("p5", "p15"):
                base[key] = [2 + int(i < 600)] * len(base[key])
                live[key] = [2 + int(i < 600 and i % 50 != 0)] * len(live[key])
        r = self.evaluate()
        self.assertAlmostEqual(r["paired"]["first"]["relative_reduction"], .02)
        self.assertTrue(r["passed"])

    def test_small_gain(self):
        for row in self.preds["first"]:
            row["p5"] = [2.1] * len(row["p5"])
        r = self.evaluate()
        self.assertFalse(r["passed"])
        self.assertEqual([k for k, v in r["paired"]["first"]["checks"].items() if not v],
                         ["reduction_at_least_2pct"])

    def test_zero_lower_bound(self):
        self.preds["first"] = list(self.preds["live"])
        self.preds["first"][0] = dict(self.preds["live"][0], p5=[5] * 12, p15=[5] * 12)
        r = self.evaluate()
        self.assertFalse(r["passed"])
        self.assertEqual(r["paired"]["first"]["lower_bound"], 0)
        self.assertEqual([k for k, v in r["paired"]["first"]["checks"].items() if not v],
                         ["positive_lower_bound"])

    def test_zero_baseline(self):
        for row in self.preds["live"]:
            row["p15"] = row["p5"]
        self.preds["first"] = self.preds["live"]
        r = self.evaluate()
        self.assertFalse(r["passed"])
        self.assertIsNone(r["paired"]["first"]["relative_reduction"])

    def test_invalid_predictions(self):
        row = self.preds["first"][0]
        correct = row["p5"]
        for bad in [float("nan"), float("inf"), 0.999, 5.001, True, "2", None, [1]]:
            row["p5"] = [bad] + correct[1:]
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.evaluate()
        row["p5"] = correct + [1] * 10
        with self.assertRaises(ValueError):
            self.evaluate()
        row["p5"] = correct
        self.preds["first"].reverse()
        with self.assertRaises(ValueError):
            self.evaluate()
        self.preds["first"].pop()
        with self.assertRaises(ValueError):
            self.evaluate()
        for name in self.preds:
            with self.assertRaises(ValueError):
                score.score(self.events, {name: self.preds[name]})

    def test_invalid_events(self):
        event = self.events[0]
        for change in (dict(user=944), dict(user=942), dict(user=943.0),
                       dict(items=[1] * 27), dict(items=list(range(-1, 26))),
                       dict(items=list(range(19)), y=[3] * 19), dict(y=[2] * 26),
                       dict(y=[3.1] * 27), dict(y=[True] * 27)):
            self.events[0] = dict(event, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.evaluate()
        with self.assertRaises(ValueError):
            score.score(self.events[1:], self.preds)


if __name__ == "__main__":
    unittest.main()
