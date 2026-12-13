"""Synthetic fixtures only. Run python3 -m unittest -v test_quadjudge.py."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import quadjudge


def fixture(n=16, **overrides):
    key, preds = [], []
    right = {"fp": range(0, 4 * n, 2), "q": range(1, 4 * n, 2), "rank1": range(4 * n)}
    right.update(overrides)
    for i in range(n * 4):
        yes = i % 4 >= 2
        key.append(dict(id=str(i), quad=10 + i // 4, variant=quadjudge.VARIANTS[i % 4],
                        gold="YES" if yes else "NO", answers=[0, 0.5] if yes else [-2], why="test"))
        for a in right:
            preds.append(dict(id=str(i), arm=a, margin=0.25 if yes == (i in right[a]) else 0))
    return key, preds


class Screen(unittest.TestCase):
    def test_screen_and_counts(self):
        key, preds = fixture()
        result = quadjudge.score(key, preds)
        self.assertEqual(result, quadjudge.score(key[::-1], preds[::-1]))
        self.assertTrue(result["screen"]["pass"])
        self.assertFalse(result["holdout_release_authorized"])
        self.assertEqual(result["items"], 64)
        self.assertEqual(result["quads"], 16)
        fp = result["arms"]["fp"]
        self.assertEqual(fp["wrong_yes_ids"], list(map(str, range(1, 64, 4))))
        self.assertEqual(fp["wrong_no_ids"], list(map(str, range(3, 64, 4))))
        self.assertEqual(fp["variants"]["omitted"]["correct"], 16)
        self.assertEqual(fp["variants"]["implied"]["correct"], 0)
        self.assertEqual(result["arms"]["rank1"]["complete_quads"], 16)
        for row in result["rank1_vs_baseline"].values():
            self.assertEqual(row["net_complete_quads"], 16)
            self.assertEqual(row["complete_quad_lift_pp"], 100)
            self.assertEqual(row["item_lift_pp"], 50)

    def test_complete_quad_lift_is_diagnostic(self):
        out = quadjudge.score(*fixture(rank1=[i for i in range(64) if i % 4 != 3]))
        self.assertTrue(out["screen"]["pass"])
        self.assertEqual(out["rank1_vs_baseline"]["q"]["net_complete_quads"], 0)
        out = quadjudge.score(*fixture(q=range(32), rank1=range(12, 64)))
        row = out["rank1_vs_baseline"]["q"]
        self.assertEqual(row["gained_complete_quad_ids"], list(range(18, 26)))
        self.assertEqual(row["lost_complete_quad_ids"], [10, 11, 12])
        self.assertEqual(row["net_complete_quads"], 5)
        self.assertEqual(row["complete_quad_lift_pp"], 31.25)

    def test_item_boundaries_and_both_baselines(self):
        for a in ("fp", "q"):
            for correct, expected in [(12, False), (13, True), (38, True), (39, False)]:
                out = quadjudge.score(*fixture(**{a: range(correct)}))
                self.assertIs(out["screen"]["pass"], expected)
            for lift, expected in [(12, False), (13, True)]:
                out = quadjudge.score(*fixture(rank1=range(32 + lift)))
                self.assertIs(out["rank1_vs_baseline"][a]["item_lift_pass"], expected)
                self.assertIs(out["screen"]["pass"], expected)
            for direction in [True, False]:
                one_way = [i for i in range(64) if (i % 4 >= 2) == direction]
                out = quadjudge.score(*fixture(**{a: one_way}))
                self.assertFalse(out["arms"][a]["bidirectional_errors"])
                self.assertFalse(out["screen"]["pass"])

    def test_wrong_size_and_exact_fraction_boundaries(self):
        for n in (15, 17):
            out = quadjudge.score(*fixture(n))
            self.assertFalse(out["screen"]["pass"])
        out = quadjudge.score(*fixture(15, fp=range(12), q=range(36), rank1=range(48)))
        self.assertTrue(out["rank1_vs_baseline"]["fp"]["pass"])
        self.assertTrue(out["rank1_vs_baseline"]["q"]["pass"])
        self.assertFalse(out["screen"]["pass"])


class Validation(unittest.TestCase):
    def test_invalid_values(self):
        for group, index, field, value in [
            (0, 0, "id", "1"), (0, 0, "id", ""), (0, 0, "quad", True),
            (0, 0, "quad", 10.0), (0, 0, "quad", -1), (0, 0, "variant", "implied"),
            (0, 0, "variant", "unknown"), (0, 0, "gold", "YES"), (0, 2, "gold", "NO"),
            (0, 0, "why", " "), (0, 0, "answers", [1, 2]), (0, 0, "answers", []),
            (0, 2, "answers", [1, 1.0]), (0, 2, "answers", [1]),
            (0, 2, "answers", [True, 0]), (0, 2, "answers", [0, float("inf")]),
            (0, 2, "answers", ["1", 2]), (0, 3, "answers", [0, 1, 2]),
            (1, 0, "arm", "q"), (1, 0, "arm", "other"), (1, 0, "id", "x"),
            (1, 0, "margin", False), (1, 0, "margin", None), (1, 0, "margin", "2"),
            (1, 0, "margin", float("nan")), (1, 0, "margin", -float("inf")),
        ]:
            with self.subTest(field=field, value=value):
                data = fixture()
                data[group][index][field] = value
                with self.assertRaises(ValueError):
                    quadjudge.score(*data)

    def test_shape(self):
        for group in range(2):
            for change in (lambda x: x.pop(), lambda x: x.clear(), lambda x: x.append(x[0]),
                           lambda x: x[0].pop("id"), lambda x: x[0].update(extra=True)):
                data = fixture()
                change(data[group])
                with self.assertRaises(ValueError):
                    quadjudge.score(*data)

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            key, preds = fixture()
            paths = [Path(tmp) / name for name in ("key.json", "preds.json")]
            paths[0].write_text(json.dumps(key))
            paths[1].write_text(json.dumps(preds).replace("0.25", "1e-400"))
            cmd = [sys.executable, "quadjudge.py", *paths]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), quadjudge.score(key, preds))
            for bad in ('[{"id":"a","id":"b"}]', '[broken', 'null'):
                paths[0].write_text(bad)
                result = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
