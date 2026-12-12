import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from scipy.special import huber

from judge import oracle, score


class Oracle(unittest.TestCase):
    def test_augmented_least_squares(self):
        rng = np.random.default_rng(1202)
        for p, b, d in ((1, 1, 4), (2, 5, 3), (4, 7, 11), (2, 4, 1)):
            X = rng.normal(size=(12*b, d))
            X[5*b:9*b] *= 20
            y = rng.normal(size=len(X))
            live_total = fixed_total = 0
            for i in range(p, 12):
                window = slice((i-p)*b, i*b)
                D = np.vstack((X[window], np.sqrt(10.0) * np.eye(d)))
                z = np.r_[y[window], np.zeros(d)]
                w = np.linalg.lstsq(D, z, rcond=None)[0]
                if i == p:
                    initial_inv = np.linalg.inv(D.T @ D)
                    fixed = w.copy()
                else:
                    residual = z - D @ fixed
                    direction = initial_inv @ D.T @ residual
                    # Independently minimize the 1-D augmented least squares objective.
                    step = np.linalg.lstsq((D @ direction)[:, None], residual, rcond=None)[0][0]
                    fixed += step * direction
                nxt = slice(i*b, (i+1)*b)
                live_total += huber(0.2, y[nxt] - X[nxt] @ w).sum()
                fixed_total += huber(0.2, y[nxt] - X[nxt] @ fixed).sum()
            np.testing.assert_allclose(oracle(X, y, p, b), (live_total, fixed_total),
                                       rtol=1e-11, atol=1e-11)

    def test_zero_gradient_and_unclipped_huber(self):
        y = np.array([0, 0, 0.1, -0.2, 4, -7.0])
        expected = 0.005 + 0.02 + 0.78 + 1.38
        np.testing.assert_allclose(oracle(np.zeros((6, 2)), y, 1, 2), (expected, expected))


def sample():
    rows = []
    for i in range(1, 13):
        arms = {}
        for name in ["exact", "woodbury", "dual"]:
            time = 125 if name == ("exact" if i % 2 else "woodbury") else 300
            arms[name] = {"decision": True, "lower": 98.0, "ns": [time]*7}
        arms["dual"].update(ns=[100]*7, upper=98.0 if i < 12 else None)
        rows.append({"name": f"bike_{i:02}", "arms": arms,
                     "truth": 98.0, "fixed": 100.0, "common_ns": [150]*7})
    return rows


class Score(unittest.TestCase):
    def test_boundaries_and_homogeneity(self):
        rows = sample()
        result = score(rows[::-1])
        self.assertTrue(result["pass"])
        r = result["domains"]["bike"]
        self.assertEqual((r["true"], r["false"], r["fallbacks"]), (12, 0, 1))
        self.assertEqual((r["audit"]["median"], r["total"]["median"]), (1.25, 1.10))
        for row in rows:
            row["fixed"] = 98.0
            for arm in row["arms"].values():
                arm["decision"] = False
        self.assertTrue(score(rows)["pass"])

    def test_all_arms_required(self):
        for arm in ("dual", "woodbury", "exact"):
            rows = sample()
            info = rows[0]["arms"][arm]
            info["lower"] = 98 + 98e-7
            self.assertTrue(score(rows)["pass"])
            info["lower"] += 1e-8
            self.assertFalse(score(rows)["pass"])
            info.update(lower=0, decision=False)
            self.assertFalse(score(rows)["pass"])

    def test_upper(self):
        rows = sample()
        dual = rows[0]["arms"]["dual"]
        dual.update(lower=0, upper=98-98e-7)
        self.assertTrue(score(rows)["pass"])
        dual["upper"] -= 1e-8
        self.assertFalse(score(rows)["pass"])
        dual["upper"] = float("inf")
        self.assertFalse(score(rows)["pass"])
        del dual["upper"]
        self.assertFalse(score(rows)["pass"])

    def test_paired_timing(self):
        rows = sample()
        for row in rows:
            row["common_ns"] = [150]*4 + [300]*3
            row["arms"]["dual"]["ns"] = [400]*3 + [100]*4
        result = score(rows)
        self.assertEqual(result["errors"], ["total median speedup below 1.1"])
        r = result["domains"]["bike"]
        self.assertAlmostEqual(r["total"]["geomean"], 275/400)
        self.assertEqual(r["total"]["wins"], 0)
        self.assertEqual(r["audit"]["wins"], 12)

    def test_paired_fastest(self):
        rows = sample()
        for row in rows:
            row["common_ns"] = [10]*7
            for arm in ("woodbury", "exact"):
                if row["arms"][arm]["ns"][0] == 125:
                    row["arms"][arm]["ns"] = [124]*7
        self.assertEqual(score(rows)["errors"], ["audit median speedup below 1.25"])

    def test_malformed(self):
        for mutate in [
            lambda r: r.pop(),
            lambda r: r[0].update(name="bike_02"),
            lambda r: r[0].update(name="bike_1"),
            lambda r: r[0].update(name="bike_13"),
            lambda r: r[0]["arms"].pop("exact"),
            lambda r: r[0]["arms"].update(prefix={}),
            lambda r: r[0].update(truth=float("nan")),
            lambda r: r[0].update(common_ns=[False]*7),
            lambda r: r[0]["arms"]["dual"].update(ns=[0]*7),
            lambda r: r[0]["arms"]["woodbury"].update(ns=[1]*8),
            lambda r: r[0]["arms"]["exact"].update(decision=1),
        ]:
            rows = sample()
            mutate(rows)
            self.assertFalse(score(rows)["pass"])

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=".") as path:
            src, dst = Path(path)/"results.json", Path(path)/"verdict.json"
            payload = json.dumps(sample())
            for content, status in ((payload, 0), (payload.replace('{"name"', '{"name":"x","name"', 1), 1)):
                src.write_text(content)
                proc = subprocess.run([sys.executable, "-B", "judge.py", str(src), str(dst)])
                self.assertEqual(proc.returncode, status)
                self.assertEqual(json.loads(dst.read_text())["pass"], status == 0)


if __name__ == "__main__":
    unittest.main()
