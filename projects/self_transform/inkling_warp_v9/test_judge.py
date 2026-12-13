"""Synthetic fixtures only. Run python3 -m unittest -v test_judge.py."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import judge


def fixture(**correct):
    key, preds = [], []
    for i in range(64):
        label = i % 2 == 0
        key.append(dict(id=str(i), pair=i // 2, gold="YES" if label else "NO", why="test"))
        for arm in judge.ARMS:
            yes = label == (i in correct.get(arm, range(0, 64, 2)))
            preds.append(dict(id=str(i), arm=arm, margin=1.5 if yes else 0))
    return key, preds


class Scoring(unittest.TestCase):
    def test_perfect_candidate(self):
        key, preds = fixture(sine=range(64), sineOnly=range(64))
        out = judge.score(key, preds)
        self.assertEqual(out, judge.score(key[::-1], preds[::-1]))
        self.assertTrue(out["headroom"]["pass"])
        self.assertTrue(out["primary"]["pass_with_headroom"])
        self.assertFalse(out["selection_authorized"])
        self.assertEqual(out["arms"]["sine"]["complete_pairs"], 32)
        self.assertEqual(out["arms"]["q"]["complete_pairs"], 0)
        self.assertEqual(out["arms"]["sine"]["fixes_vs_q"], 32)
        self.assertEqual(out["oracle"]["fraction"], 1)
        contrasts = out["primary"]["comparisons"]
        self.assertEqual(set(contrasts), {"q", "translation", "rotation", "lora", "steer", "retrieve"})
        for row in contrasts.values():
            self.assertEqual(row["wins"], 32)
            self.assertEqual(row["sign_p"], 2**-32)
            self.assertEqual(row["holm_p"], 6 * 2**-32)
            self.assertEqual(row["accuracy_edge_pp"], 50)

    def test_tied_scores_changed_predictions(self):
        out = judge.score(*fixture(steer=range(1, 64, 2)))
        disc = out["prediction_discordance_vs_sine"]
        self.assertEqual(disc["q"]["pairs"], 0)
        self.assertAlmostEqual((1 - disc["q"]["upper_97_5_if_zero"])**32, .025)
        self.assertEqual(disc["steer"]["pairs"], 32)
        self.assertIsNone(disc["steer"]["upper_97_5_if_zero"])
        self.assertEqual(out["primary"]["comparisons"]["steer"]["sign_p"], 1)
        self.assertEqual(out["primary"]["comparisons"]["steer"]["ties"], 32)
        self.assertFalse(out["primary"]["pass_with_headroom"])
        self.assertEqual(out["oracle"]["recovered"], 0)

    def test_net_counts_and_ids(self):
        out = judge.score(*fixture(q=[0, 1, 2, 4], sine=[2, 3, 6, 7]))
        arm = out["arms"]["sine"]
        self.assertEqual(arm["fix_ids"], ["3", "6", "7"])
        self.assertEqual(arm["loss_ids"], ["0", "1", "4"])
        self.assertEqual(arm["net_correct_vs_q_by_pair"][:4], [-2, 1, -1, 2])
        self.assertEqual(arm["complete_pair_indices"], [1, 3])
        row = out["primary"]["comparisons"]["q"]
        self.assertEqual((row["wins"], row["losses"], row["ties"]), (2, 2, 28))
        self.assertEqual(row["sign_p"], 11/16)
        self.assertFalse(row["edge_pass"])

    def test_headroom_boundaries(self):
        for count, expected in [(19, False), (20, True), (35, True), (36, False), (41, False)]:
            out = judge.score(*fixture(q=range(count), sine=range(64)))
            self.assertEqual(out["headroom"]["pass"], expected)
            self.assertEqual(out["primary"]["pass_with_headroom"], expected)

    def test_oracle_union_and_strict_threshold(self):
        for count, expected in [(5, False), (6, True)]:
            out = judge.score(*fixture(q=range(34), translation=range(36), rotation=range(35, 37),
                                       sine=range(36, 38), sineOnly=range(38, 34+count),
                                       lora=range(64), steer=range(64), retrieve=range(64)))
            self.assertEqual(out["oracle"]["recovered"], count)
            self.assertEqual(out["oracle"]["fraction"], count / 30)
            self.assertIs(out["oracle"]["above_one_sixth"], expected)
        oracle = judge.score(*fixture(q=range(64)))["oracle"]
        self.assertIsNone(oracle["fraction"])
        self.assertIsNone(oracle["above_one_sixth"])

    def test_edge_cutoff_and_single_failed_contrast(self):
        for gain in (3, 4):
            out = judge.score(*fixture(sine=range(64), retrieve=range(64 - gain)))
            row = out["primary"]["comparisons"]["retrieve"]
            self.assertEqual(row["edge_pass"], gain == 4)
            self.assertFalse(out["primary"]["all_comparisons_pass"])

    def test_holm_step_down(self):
        raw = dict(a=Fraction(1, 200), b=Fraction(1, 100), c=Fraction(11, 1000), d=Fraction(1))
        self.assertEqual(judge.holm(raw), dict(a=Fraction(1, 50), b=Fraction(3, 100),
                                              c=Fraction(3, 100), d=Fraction(1)))
        self.assertEqual(judge.sign_p(0, 0), 1)
        self.assertEqual(judge.sign_p(4, 1), Fraction(6, 32))
        self.assertEqual(judge.sign_p(1, 4), Fraction(31, 32))


class Validation(unittest.TestCase):
    def test_invalid_rows(self):
        for group, field, value in [
            (0, "id", ""), (0, "id", "1"), (0, "id", 1), (0, "pair", True),
            (0, "pair", 0.0), (0, "pair", -1), (0, "pair", 32), (0, "pair", 1),
            (0, "gold", "NO"), (0, "gold", "yes"), (0, "why", None), (0, "why", " "),
            (1, "arm", "steer"), (1, "arm", "unknown"), (1, "arm", []),
            (1, "id", "1"), (1, "id", "missing"), (1, "id", None),
            (1, "margin", True), (1, "margin", "1"), (1, "margin", None),
            (1, "margin", float("nan")), (1, "margin", float("inf")), (1, "margin", -float("inf")),
        ]:
            with self.subTest(group=group, field=field, value=value):
                data = fixture()
                data[group][0][field] = value
                with self.assertRaises(ValueError):
                    judge.score(*data)

    def test_shape(self):
        for group in range(2):
            for change in (lambda rows: rows.pop(), lambda rows: rows.append(rows[0]),
                           lambda rows: rows[0].pop("id"), lambda rows: rows[0].update(extra=True)):
                data = fixture()
                change(data[group])
                with self.assertRaises(ValueError):
                    judge.score(*data)

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            key, preds = fixture()
            paths = [Path(tmp) / name for name in ("key.json", "preds.json")]
            for path, data in zip(paths, (key, preds)):
                path.write_text(json.dumps(data))
            paths[1].write_text(paths[1].read_text().replace("1.5", "1e-400"))
            cmd = [sys.executable, "judge.py", *paths]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), judge.score(key, preds))
            for invalid in ('[{"id":"1","id":"0"}]', '[invalid', 'null'):
                paths[1].write_text(invalid)
                result = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
