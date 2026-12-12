"""Synthetic scorer tests. Run python3 -B judge/test_score.py from the project."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

import score

HERE = Path(__file__).resolve().parent


def grid(x):
    return [[x] * 12 for _ in range(8)]


def arm(loss, accuracy, retention):
    return dict(curve=grid(loss), accuracy=grid(accuracy), retention=[retention] * 8,
                reversible=True, max_step=0.0625, gradient_examples=24576, edits=96)


def sample():
    return [dict(seed=i, kind="labels" if i < 48 else "image",
                 B=arm(1, .7, 1), C=arm(.98, .75, 1.02)) for i in range(96)]


def run_cli(data, expected_code):
    with TemporaryDirectory(dir=HERE) as temp:
        source, out = Path(temp) / "rows.json", Path(temp) / "verdict.json"
        source.write_text(json.dumps(data))
        proc = subprocess.run([sys.executable, "-B", str(HERE / "score.py"), source, out])
        assert proc.returncode == expected_code, proc.returncode
        return json.loads(out.read_text())


class ScorerTests(unittest.TestCase):
    def test_cli_boundary_pass(self):
        verdict = run_cli(sample(), 0)
        self.assertTrue(verdict["pass"])
        for kind in ("image", "labels"):
            r = verdict["kinds"][kind]
            self.assertEqual(r["median_relative_reduction"], .02)
            self.assertEqual(r["median_retention_worsening"], .02)
            self.assertEqual(r["means"]["C"], dict(loss=.98, accuracy=.75, retention=1.02))
            self.assertEqual(r["sign_test"]["p_one_sided"], 2 ** -48)
            self.assertEqual(r["median_ci95"]["ranks_1_based"], [17, 32])

    def test_cli_sign_test_and_joint_gate(self):
        rows = sample()
        for row in rows:
            wins = 31 if row["kind"] == "labels" else 32
            if row["seed"] % 48 >= wins:
                row["C"]["curve"] = grid(1)
        verdict = run_cli(rows, 0)
        self.assertTrue(verdict["valid"])
        self.assertFalse(verdict["pass"])
        labels, image = (verdict["kinds"][k] for k in ("labels", "image"))
        self.assertTrue(image["pass"])
        self.assertFalse(labels["pass"])
        self.assertEqual(labels["sign_test"]["ties"], 17)
        self.assertEqual(labels["sign_test"]["nonwins"], 17)
        self.assertAlmostEqual(labels["sign_test"]["p_one_sided"], .02973168762688516)
        self.assertAlmostEqual(image["sign_test"]["p_one_sided"], .01465247336026465)
        self.assertEqual(labels["median_ci95"]["lower"], 0)
        self.assertEqual(image["median_ci95"]["lower"], .02)

    def test_small_effect_and_retention_failure(self):
        rows = sample()
        for row in rows:
            if row["kind"] == "labels":
                row["C"]["curve"] = grid(.981)
            else:
                row["C"]["retention"] = [1.021] * 8
        verdict = score.score(rows)
        self.assertFalse(verdict["pass"])
        for r in verdict["kinds"].values():
            self.assertFalse(r["pass"])
            self.assertEqual(sum(r["gates"].values()), 2)

    def test_paired_means_and_slices(self):
        rows = sample()
        for row in rows[:48]:
            row["C"]["curve"] = [[.5] * 3 + [1] * 8 + [2 if t < 4 else 1] for t in range(8)]
            row["B"]["retention"] = [1, 3] * 4
            row["C"]["retention"] = [2] * 8
        rows[0]["B"]["curve"] = grid(1000)
        rows[0]["C"]["curve"] = grid(2000)
        r = score.score(rows)["kinds"]["labels"]
        self.assertEqual(r["median_retention_worsening"], 0)
        self.assertAlmostEqual(float(r["median_relative_reduction"]), 1 / 12)
        self.assertEqual(r["sign_test"]["losses"], 1)
        for label, expected in zip(("early", "last_step", "first_four_tasks", "second_four_tasks"),
                                   (.5, -.5, 1 / 24, 1 / 8)):
            self.assertAlmostEqual(float(r["diagnostics"][label]["median_relative_reduction"]), expected)

    def test_cli_rejects_invalid(self):
        rows = sample()
        rows[0]["B"]["reversible"] = False
        verdict = run_cli(rows, 2)
        self.assertFalse(verdict["pass"])
        self.assertFalse(verdict["valid"])
        self.assertIn("reversible", verdict["errors"][0])

    def test_invalid_arms(self):
        for key, value in [("curve", grid(-1)), ("curve", grid(float("nan"))),
                           ("curve", grid(float("inf"))), ("curve", grid(True)),
                           ("curve", grid(0)), ("curve", [[1] * 8] * 12),
                           ("accuracy", grid(1.1)), ("accuracy", grid(-.1)),
                           ("retention", [1] * 7), ("retention", [0] * 8),
                           ("max_step", 0), ("max_step", .06250001), ("reversible", 1),
                           ("gradient_examples", 24575), ("edits", 95)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                rows = sample()
                rows[0]["B"][key] = value
                score.score(rows)

    def test_invalid_streams(self):
        for key, value in [("seed", 95), ("seed", True), ("kind", "image"), ("kind", "label")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                rows = sample()
                rows[0][key] = value
                score.score(rows)
        with self.assertRaises(ValueError):
            score.score(sample()[:-1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
