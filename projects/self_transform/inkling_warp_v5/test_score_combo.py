"""Synthetic inputs only. Run python3 -B -m unittest -v test_score_combo."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from score_combo import score


def fixture():
    gold = []
    for i in range(6):
        payload = f'"bytes={i * 100}-{i * 100 + 99}"'
        gold.extend([dict(id=f"y{i}", pair=str(i), label="YES", expected=payload),
                     dict(id=f"n{i}", pair=str(i), label="NO", expected="NO")])
    rows = [dict(id=g["id"], arm=arm, text=g["expected"])
            for arm in ("base", "joint", "rewrite", "prompted", "lookup") for g in gold]
    return gold, rows


class ComboTest(unittest.TestCase):
    def test_perfect(self):
        gold, rows = fixture()
        for row in rows:
            row["text"] = "\n " + row["text"] + "\t"
        report = score(gold[::-1], rows[::-1])
        self.assertEqual((report["cases"], report["pairs"]), (12, 6))
        for arm in report["arms"].values():
            self.assertEqual(arm["correct"], 12)
            self.assertEqual(arm["both_correct_pairs"], 6)
            self.assertEqual(sum(arm.values()), 18)

    def test_error_partition_and_comparison(self):
        gold, rows = fixture()
        changes = {"base": {"n0": "yes", "y0": "NO", "y1": '"bytes=0-99"', "n2": '"bytes=1-2"'},
                   "joint": {"y3": "NO", "n3": "No", "y1": "bytes=100-199"},
                   "rewrite": {"y0": '"bytes=0-99" trailing'},
                   "lookup": {"y5": '"bytes=500-0599"'}}
        for row in rows:
            row["text"] = changes.get(row["arm"], {}).get(row["id"], row["text"])
        result = score(gold, rows)["arms"]
        self.assertEqual(result["base"], dict(correct=8, both_correct_pairs=3, refusal_misses=2,
                         false_refusals=1, wrong_payloads=1, malformed=1, fixes=0, losses=0,
                         net_correct=0, pair_fixes=0, pair_losses=0, net_correct_pairs=0))
        self.assertEqual(result["joint"], dict(correct=9, both_correct_pairs=4, refusal_misses=1,
                         false_refusals=1, wrong_payloads=1, malformed=2, fixes=3, losses=2,
                         net_correct=1, pair_fixes=2, pair_losses=1, net_correct_pairs=1))
        self.assertEqual(result["prompted"]["fixes"], 4)
        self.assertEqual(result["prompted"]["pair_fixes"], 3)
        self.assertEqual(result["lookup"]["malformed"], 1)
        self.assertEqual(result["rewrite"]["wrong_payloads"], 1)
        for arm in result.values():
            self.assertEqual(sum(arm[k] for k in
                             ("correct", "refusal_misses", "false_refusals", "wrong_payloads")), 12)

    def test_no_repair(self):
        gold, rows = fixture()
        for i, value in enumerate(["bytes=0-99", '"NO"', '"bytes=100-199"\nNO', "no",
                                   "YES", "", '"bytes=300-300"', "NO.", " no ", "NO\nNO",
                                   '“bytes=500-599”', "N O"]):
            rows[i]["text"] = value
        base = score(gold, rows)["arms"]["base"]
        self.assertEqual(base["correct"], 0)
        self.assertEqual(base["malformed"], 11)
        self.assertEqual(base["refusal_misses"], 6)
        self.assertEqual(base["wrong_payloads"], 6)

    def test_constant_no(self):
        gold, rows = fixture()
        for row in rows:
            row["text"] = "NO"
        base = score(gold, rows)["arms"]["base"]
        self.assertEqual((base["correct"], base["both_correct_pairs"], base["false_refusals"]),
                         (6, 0, 6))

    def test_gold_errors(self):
        gold, rows = fixture()
        bad_keys = [None, {}, gold[:-1], gold + [gold[0]], [gold[0]] + gold[:-1]]
        for patch in [dict(id=""), dict(pair=None), dict(pair="unknown"), dict(pair="2"),
                      dict(label="no"), dict(label="NO", expected="NO"), dict(expected="NO"),
                      dict(expected='"bytes=2-1"'), dict(expected='"bytes=00-1"'),
                      dict(expected="bytes=0-99"), dict(expected='"bytes=0-99" ')]:
            bad_keys.append([dict(gold[0], **patch)] + gold[1:])
        bad_keys.append([gold[0], dict(gold[1], expected='"NO"')] + gold[2:])
        for bad in bad_keys:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                score(bad, rows)

    def test_coverage_errors(self):
        gold, rows = fixture()
        for invalid in [[], rows[:-1], rows[12:], rows + [rows[0]], [rows[1]] + rows[1:],
                        [None] + rows[1:], [dict(rows[0], text=None)] + rows[1:],
                        [dict(rows[0], arm="example")] + rows[1:],
                        [dict(rows[0], id="unknown")] + rows[1:]]:
            with self.subTest(bad=invalid), self.assertRaises(ValueError):
                score(gold, invalid)

    def test_cli(self):
        gold, rows = fixture()
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            key = Path(directory) / "gold.json"
            out = Path(directory) / "answers.jsonl"
            key.write_text(json.dumps(gold), encoding="utf-8")
            cmd = [sys.executable, Path(__file__).with_name("score_combo.py"), key, out]
            valid = "".join(json.dumps(r) + "\n" for r in rows)
            out.write_text(valid, encoding="utf-8")
            self.assertEqual(json.loads(subprocess.check_output(cmd)), score(gold, rows))
            for invalid in [valid + "\n", valid[:-3], valid.replace('"id":', '"id":"x","id":', 1),
                            valid.replace('"id":', '"unused":NaN,"id":', 1)]:
                out.write_text(invalid, encoding="utf-8")
                completed = subprocess.run(cmd, capture_output=True)
                self.assertEqual(completed.returncode, 2)
                self.assertFalse(completed.stdout)


if __name__ == "__main__":
    unittest.main()
