"""Run from confidence with PYTHONPATH=.. python3 -B -m unittest -v."""
import copy
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import judge


TAILS = {"S1": [-10], "S2": [10, -10, -10], "S3": [-10, -10], "S4": [-10, -10, -10]}
CELLS = {"S1": ("10", "00"), "S2": ("1100", "0100"),
         "S3": ("1", "0"), "S4": ("1", "0")}


def synthetic(deltas=(1, 1, -1, 0)):
    """Positive deltas use identical hard signatures with different magnitudes.

    Fit gaps alternate 3 and 1, so the unlabelled intercept is exactly -2.
    A negative delta puts some YES examples below the calibrated cutoff.
    """
    data, fit, val, bounds = [], [], [], {}
    for task, delta in zip(TAILS, deltas):
        bounds[task] = {"facts": {"complete": 16 - max(0, delta)}}
        for split, rows, count in (("fit", fit, 24), ("val", val, 16)):
            for i in range(count):
                gaps = (3, 1)
                if split == "val":
                    gaps = (1 if i < -delta else 3, 1 if i < delta else -1)
                for side, label in enumerate(("YES", "NO")):
                    uid = f"{task}-{split}-{i}-{side}"
                    data.append(dict(id=uid, task=task, split=split, text="synthetic",
                                     cell=CELLS[task][side], gold=label, pair=i))
                    for q, m in enumerate([gaps[side]] + TAILS[task]):
                        rows.append(dict(id=uid, q=q, margin=m))
    return data, fit, val, bounds


def change(rows, uid, q, margin):
    [entry] = [r for r in rows if r["id"] == uid and r["q"] == q]
    entry["margin"] = margin


class CalibrationTests(unittest.TestCase):
    def test_known_cutoffs_decisions_and_totals(self):
        args = synthetic()
        self.assertEqual(len(args[1]), 624)
        self.assertEqual(len(args[2]), 416)
        report = judge.evaluate(*args)
        self.assertTrue(report["blind_locked"])
        self.assertFalse(report["training_authorized"])
        self.assertFalse(report["fit_labels_used_for_calibration"])
        self.assertTrue(report["control_gate_passed"])
        for t in report["tasks"].values():
            self.assertEqual(t["intercept"], -2)
            self.assertEqual(t["cutoff"], 2)
            self.assertEqual(t["raw"]["ordered"], 16)
            self.assertEqual(t["calibrated"]["ordered"], 16)
            self.assertEqual(t["raw"]["correct"] + len(t["corrected_ids"]) -
                             len(t["broken_ids"]), t["calibrated"]["correct"])
        self.assertEqual(report["tasks"]["S1"]["corrected_ids"], ["S1-val-0-1"])
        self.assertEqual(report["tasks"]["S3"]["broken_ids"], ["S3-val-0-0"])
        totals = report["totals"]
        self.assertEqual(totals["validation_pairs"], 64)
        self.assertEqual(totals["raw"]["complete_pairs"], 62)
        self.assertEqual(totals["hard_fact_ceiling"], 62)
        self.assertEqual(totals["calibrated"]["complete_pairs"], 63)
        self.assertEqual(totals["tasks_above_ceiling"], 2)
        self.assertEqual(totals["gain_over_ceiling"], 1)

    def test_reverse_all_fit_labels_and_shuffle(self):
        data, fit, val, bounds = synthetic()
        original = judge.evaluate(data, fit, val, bounds)
        for row in data:
            if row["split"] == "fit":
                row["gold"] = "NO" if row["gold"] == "YES" else "YES"
                row["cell"] = "unused"
                row["text"] = "unused"
        self.assertEqual(judge.evaluate(data, fit, val, bounds), original)
        rng = random.Random(471)
        for rows in (data, fit, val):
            rng.shuffle(rows)
        self.assertEqual(judge.evaluate(data, fit, val, bounds), original)

    def test_fit_only_and_task_isolation(self):
        data, fit, val, bounds = synthetic()
        before = judge.evaluate(data, fit, val, bounds)["tasks"]
        for i in range(24):
            change(fit, f"S1-fit-{i}-0", 0, 1)
            change(fit, f"S1-fit-{i}-1", 0, -1)
        after = judge.evaluate(data, fit, val, bounds)["tasks"]
        self.assertEqual(after["S1"]["intercept"], 0)
        self.assertEqual(after["S1"]["raw"], after["S1"]["calibrated"])
        for task in ("S2", "S3", "S4"):
            self.assertEqual(before[task], after[task])
        for i in range(16):
            change(val, f"S2-val-{i}-0", 0, 8)
        updated = judge.evaluate(data, fit, val, bounds)["tasks"]
        self.assertEqual([t["intercept"] for t in updated.values()], [0, -2, -2, -2])

    def test_at_cutoff_and_zero(self):
        args = synthetic()
        change(args[2], "S1-val-0-1", 0, 2)
        change(args[2], "S1-val-1-0", 0, 2)
        change(args[2], "S1-val-1-1", 0, 0)
        task = judge.evaluate(*args)["tasks"]["S1"]
        self.assertEqual(task["corrected_ids"], ["S1-val-0-1"])
        self.assertEqual(task["broken_ids"], ["S1-val-1-0"])
        self.assertEqual(task["calibrated"]["complete_pairs"], 15)
        self.assertEqual(task["raw"]["complete_pairs"], 15)

    def test_strict_total_and_minimum_two_tasks(self):
        for gains, expected in [((1, 1, -1, 0), True), ((1, 1, -2, 0), False),
                                ((2, 3, -6, 0), False), ((5, 0, 0, 0), False),
                                ((0, 0, 0, 0), False), ((1, 1, 1, 1), True)]:
            with self.subTest(gains=gains):
                result = judge.evaluate(*synthetic(gains))
                self.assertEqual(result["totals"]["gain_over_ceiling"], sum(gains))
                self.assertIs(result["control_gate_passed"], expected)
                self.assertFalse(result["training_authorized"])
                self.assertTrue(result["blind_locked"])

    def test_recompute_hard_ceiling_with_conflicting_signatures(self):
        # Two equal-weight opposing edges and a self-loop. At most one wins.
        pairs = [("p0", "n0"), ("p1", "n1"), ("p2", "n2")]
        facts = {"p0": [1, 0], "n0": [0, 1], "p1": [0, 1], "n1": [1, 0],
                 "p2": [0, 1], "n2": [0, 1]}
        edges = [["01", "10"], ["10", "01"], ["01", "01"]]
        bounds = {"facts": {"complete": 1, "edges": edges}}
        self.assertEqual(judge.check_ceiling("S1", bounds, pairs, facts), 1)
        edges[0][0] = "00"
        with self.assertRaises(ValueError):
            judge.check_ceiling("S1", bounds, pairs, facts)


class InputTests(unittest.TestCase):
    def test_fact_coverage_both_splits(self):
        data, fit, val, bounds = synthetic()
        for rows, foreign in ((fit, val), (val, fit)):
            cases = [rows[1:], rows[:-1], rows + rows[:1], [foreign[0]] + rows[1:],
                     [rows[1]] + rows[1:], rows + [None], rows + [{}]]
            for patch in (dict(id=[]), dict(id="unknown"), dict(extra=1), dict(q=-1),
                          dict(q=True), dict(q=0.0), dict(q=2), dict(margin="0"),
                          dict(margin=False), dict(margin=None), dict(margin=math.nan),
                          dict(margin=math.inf), dict(margin=-math.inf), dict(margin=10**400)):
                cases.append([dict(rows[0], **patch)] + rows[1:])
            for bad in cases:
                with self.assertRaises(ValueError):
                    judge.evaluate(data, bad if rows is fit else fit,
                                   bad if rows is val else val, bounds)

    def test_bad_bounds_and_malformed_data(self):
        data, fit, val, bounds = synthetic()
        for bad in (None, {}, dict(bounds, S5={}), dict(bounds, S4=None)):
            with self.assertRaises(ValueError):
                judge.evaluate(data, fit, val, bad)
        for invalid in (False, 15.0, 14, -1, 17, "15", math.inf, math.nan):
            modified = copy.deepcopy(bounds)
            modified["S1"]["facts"]["complete"] = invalid
            with self.assertRaises(ValueError):
                judge.evaluate(data, fit, val, modified)
        for bad in (data[1:], data[:-1], data + data[:1],
                    [dict(data[0], gold="NO")] + data[1:]):
            with self.assertRaises(ValueError):
                judge.evaluate(bad, fit, val, bounds)

    def test_cli(self):
        here = Path(__file__).resolve().parent
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, name) for name in ("data.json", "fit.jsonl", "margins.jsonl",
                                                  "bounds.json")]
            for path, records in zip(paths, args):
                text = (json.dumps(records) if path.suffix == ".json" else
                        "".join(json.dumps(r) + "\n" for r in records))
                path.write_text(text, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "judge.py", *paths],
                                      cwd=here, text=True, capture_output=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(json.loads(good.stdout), judge.evaluate(*args))
            self.assertEqual(run().stdout, good.stdout)
            for raw in ("", "\n", "{", '{"id":0,"id":1}', "NaN",
                        '{"id":"S1-fit-0-0","q":0,"margin":1e999}'):
                paths[1].write_text(raw, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()
