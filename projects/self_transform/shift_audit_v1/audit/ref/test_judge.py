import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from judge import oracle, score


def sample():
    rows = []
    for d in ("mnist", "har"):
        for i in range(12):
            yes = d == "har"
            times = {"dual": 100, "exact": 200, "prefix": 200, "woodbury": 200}
            times[("exact", "prefix", "woodbury")[i % 3]] = 125
            arms = {a: {"lower": 98.0, "decision": yes, "ns": [t] * 7} for a, t in times.items()}
            rows.append({"name": f"{d}_{i}", "truth": 98.0 if yes else 99.0,
                         "fixed": 100.0, "common_ns": [150] * 7, "arms": arms})
    return rows


class Scoring(unittest.TestCase):
    def test_inclusive_thresholds(self):
        report = score(sample())
        self.assertTrue(report["pass"], report["errors"])
        self.assertEqual(report["domains"]["mnist"]["false"], 12)
        self.assertEqual(report["domains"]["har"]["true"], 12)
        for info in report["domains"].values():
            self.assertEqual(info["audit"]["median"], 1.25)
            self.assertEqual(info["total"]["median"], 1.10)
            self.assertEqual(info["total"]["wins"], 12)
            self.assertEqual(info["arms"]["prefix"]["correct"], 12)

    def test_pair_before_median(self):
        rows = sample()
        for r in rows[:12]:
            r["common_ns"] = [150, 150, 150, 150, 300, 300, 300]
            r["arms"]["dual"]["ns"] = [100, 400, 400, 400, 100, 100, 100]
        report = score(rows)
        self.assertEqual(report["errors"], ["mnist total median speedup below 1.1"])
        self.assertEqual(report["domains"]["mnist"]["total"]["median"], 275 / 400)
        self.assertEqual(report["domains"]["mnist"]["audit"]["median"], 1.25)

    def test_best_baseline_and_per_domain_gate(self):
        rows = sample()
        for r in rows:
            r["common_ns"] = [5] * 7
            for a in ("exact", "prefix", "woodbury"):
                if r["arms"][a]["ns"][0] == 125:
                    r["arms"][a]["ns"] = [124 if r["name"].startswith("har") else 190] * 7
        report = score(rows)
        self.assertEqual(report["errors"], ["har audit median speedup below 1.25"])
        self.assertEqual(report["domains"]["har"]["audit"]["median"], 1.24)

    def test_geomean_and_worst(self):
        rows = sample()
        rows[0]["arms"]["dual"]["ns"] = [200] * 7
        metric = score(rows)["domains"]["mnist"]["audit"]
        self.assertEqual(metric["worst"], 0.625)
        self.assertEqual(metric["wins"], 11)
        self.assertAlmostEqual(metric["geomean"], 1.25 * 0.5 ** (1 / 12))

    def test_bounds_and_decisions(self):
        for arm in ("dual", "exact", "prefix", "woodbury"):
            rows = sample()
            info = rows[-1]["arms"][arm]
            info["lower"] = 98 + 98e-7
            self.assertTrue(score(rows)["pass"])
            info["lower"] += 1e-9
            self.assertFalse(score(rows)["pass"])
            info["lower"] = 0
            info["decision"] = False
            self.assertFalse(score(rows)["pass"])

    def test_malformed(self):
        mutations = [
            lambda r: r.pop(),
            lambda r: r[0].update(name="mnist_1"),
            lambda r: r[0].update(name="har_other"),
            lambda r: r[0].update(name="other_test"),
            lambda r: r[0].pop("truth"),
            lambda r: r[0].update(fixed=float("nan")),
            lambda r: r[0].update(truth=-1),
            lambda r: r[0].update(common_ns=[True] * 7),
            lambda r: r[0]["arms"].pop("prefix"),
            lambda r: r[0]["arms"].update(extra={}),
            lambda r: r[0]["arms"]["dual"].update(lower=-float("inf")),
            lambda r: r[0]["arms"]["exact"].update(decision=0),
            lambda r: r[0]["arms"]["prefix"].update(ns=[3] * 6),
            lambda r: r[0]["arms"]["woodbury"].update(ns=[0] * 7),
        ]
        for mutate in mutations:
            rows = sample()
            mutate(rows)
            self.assertFalse(score(rows)["pass"])
        rows = sample()
        for row in rows:
            row["truth"] = 99.0
            for info in row["arms"].values():
                info["decision"] = False
        self.assertFalse(score(rows)["pass"])

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=".") as path:
            src, dst = Path(path)/"rows.json", Path(path)/"result.json"
            payload = json.dumps(sample())
            for content, status in ((payload, 0), (payload.replace('{"name"', '{"name": "a", "name"', 1), 1)):
                src.write_text(content)
                proc = subprocess.run([sys.executable, "-B", "judge.py", str(src), str(dst)])
                self.assertEqual(proc.returncode, status)
                self.assertEqual(json.loads(dst.read_text())["pass"], status == 0)


class Oracle(unittest.TestCase):
    def test_reference(self):
        rng = np.random.default_rng(20261212)
        for n, d, p, b in [(40, 8, 2, 5), (33, 18, 1, 4), (20, 1, 1, 1), (6, 3, 2, 3)]:
            X, y = rng.normal(size=(n, d)), rng.normal(size=n)
            reg = np.sqrt(10.0) * np.eye(d)
            def fit(k):
                return np.linalg.lstsq(np.vstack((X[:k], reg)), np.r_[y[:k], np.zeros(d)], rcond=None)[0]
            fixed = fit(p*b)
            inverse = np.linalg.inv(X[:p*b].T @ X[:p*b] + 10.0 * np.eye(d))
            live_sse = fixed_sse = 0.0
            for k in range(p*b, n, b):
                x, z = X[k:k+b], y[k:k+b]
                live_sse += np.linalg.norm(z - x @ fit(k)) ** 2
                fixed_sse += np.linalg.norm(z - x @ fixed) ** 2
                fixed += (p*b/(k+b)) * (inverse @ x.T) @ (z - x @ fixed)
            np.testing.assert_allclose(oracle(X, y, p, b), (live_sse, fixed_sse), rtol=1e-12, atol=1e-12)


if __name__ == "__main__":
    unittest.main()
