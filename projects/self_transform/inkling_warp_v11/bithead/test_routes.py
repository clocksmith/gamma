"""Synthetic checks for route_score.py. Run python3 -B -m unittest -v test_routes."""
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import route_score as judge


CONTROLS = ("adam4", "adam8", "warm4", "warm8", "rr4", "rr8", "half4", "byte8")
DIGESTS = [hashlib.sha256(f"synthetic route {i}".encode()).hexdigest() for i in range(1024)]


def synthetic(extra=("unrestricted",)):
    # Deliberately non-sorted, non-contiguous source indices.
    indices = [3*i + (5000 if i % 2 else 0) for i in range(1024)]
    gold = [i % 64 for i in range(1024)]
    panel = {"assess": [[indices[i], y, DIGESTS[i]] for i, y in enumerate(gold)],
             "other": {"ignored": [1, "anything"]}}
    roster = {"primary": "BF01", "controls": list(CONTROLS),
              "arms": [*CONTROLS, "BF01", *extra]}
    rows = [dict(arm=a, indices=indices.copy(), predicted=gold.copy()) for a in roster["arms"]]
    for a in CONTROLS:
        errors(rows, a, range(52))
    return panel, roster, rows


def errors(rows, name, wrong):
    [row] = [r for r in rows if r["arm"] == name]
    wrong = set(wrong)
    row["predicted"] = [(i + int(i in wrong)) % 64 for i in range(1024)]


def clustered(n_classes, n_per_class):
    return [64 * k + c for k in range(n_per_class) for c in range(n_classes)]


class ArithmeticTests(unittest.TestCase):
    def test_exact_upper_tail_against_exhaustive_coin_flips(self):
        for n in range(11):
            totals = [sum(x) for x in itertools.product((0, 1), repeat=n)]
            for won in range(n+1):
                expected = Fraction(sum(x >= won for x in totals), len(totals))
                self.assertEqual(judge.sign_p(won, n - won), expected)
        self.assertEqual(judge.sign_p(64, 0), Fraction(1, 2**64))
        self.assertEqual(judge.sign_p(0, 64), 1)

    def test_holm_against_rank_formula_including_ties_and_cap(self):
        p = dict(zip(CONTROLS, [Fraction(x, 1000) for x in (210, 2, 3, 3, 950, 999, 15, 2)]))
        expected = {}
        for a, value in p.items():
            adjusted = [z * sum(x >= z for x in p.values()) for z in p.values() if z <= value]
            expected[a] = min(Fraction(1), max(adjusted))
        self.assertEqual(judge.holm(p), expected)
        self.assertEqual(judge.holm(dict(reversed(list(p.items())))), expected)
        self.assertEqual(judge.holm({a: Fraction(1, 320) for a in CONTROLS}),
                         {a: Fraction(1, 40) for a in CONTROLS})

    def test_sign_and_discordance_not_confused_with_class_wins(self):
        panel, roster, rows = synthetic(("other", "perfect", "identical", "opposite_errors"))
        errors(rows, "BF01", [64, 2, 3])
        errors(rows, "identical", [64, 2, 3])
        errors(rows, "other", [0, 1, 65, 3])
        errors(rows, "opposite_errors", [0, 66, 67])
        report = judge.evaluate(panel, roster, rows)
        primary = report["arms"]["BF01"]
        self.assertEqual(primary["correct"], 1021)
        self.assertEqual(primary["count"], 1024)
        self.assertEqual(primary["accuracy"], 1021 / 1024)
        self.assertEqual(primary["per_class_correct"], [15, 16, 15, 15] + [16] * 60)
        comp = report["comparisons"]
        other = comp["other"]
        self.assertEqual((other["corrected"], other["broken"]), (3, 2))
        self.assertEqual(other["accuracy_difference_pp"], 100 / 1024)
        self.assertEqual((other["classes_won"], other["classes_tied"], other["classes_lost"]),
                         (1, 62, 1))
        self.assertEqual(other["one_sided_sign_p"], .75)
        self.assertEqual(other["one_sided_sign_p_exact"], "3/4")
        self.assertEqual(comp["perfect"]["accuracy_difference_pp"], -300 / 1024)
        self.assertEqual(comp["perfect"]["one_sided_sign_p"], 1)
        for name, count in (("identical", 0), ("opposite_errors", 3)):
            self.assertEqual(comp[name]["non_tied_classes"], 0)
            self.assertEqual(comp[name]["one_sided_sign_p"], 1)
            self.assertEqual((comp[name]["broken"], comp[name]["corrected"]), (count, count))


class GateTests(unittest.TestCase):
    def test_five_points_means_52_items_on_this_panel(self):
        panel, roster, rows = synthetic(())
        before = judge.evaluate(panel, roster, rows)
        self.assertTrue(before["quality_gate"])
        self.assertEqual(len(before["comparisons"]), 8)
        for a in CONTROLS:
            entry = before["comparisons"][a]
            self.assertEqual(entry["accuracy_difference_pp"], 5.078125)
            self.assertEqual(entry["one_sided_sign_p"], 2**-52)
            self.assertEqual(entry["holm_adjusted_p"], 8 * 2**-52)
            self.assertTrue(entry["control_pass"])
            errors(rows, a, range(51))
            after = judge.evaluate(panel, roster, rows)
            self.assertFalse(after["quality_gate"])
            self.assertTrue(after["comparisons"][a]["holm_at_most_0_025"])
            self.assertFalse(after["comparisons"][a]["gain_at_least_5pp"])
            errors(rows, a, range(52))

    def test_class_significance_is_required_for_every_control(self):
        panel, roster, rows = synthetic()
        for name in CONTROLS:
            errors(rows, name, clustered(5, 11))
            result = judge.evaluate(panel, roster, rows)
            comp = result["comparisons"]
            self.assertFalse(result["quality_gate"])
            self.assertEqual([a for a in CONTROLS if not comp[a]["control_pass"]], [name])
            self.assertTrue(comp[name]["gain_at_least_5pp"])
            self.assertEqual(comp[name]["holm_adjusted_p"], 1 / 32)
            errors(rows, name, range(52))

    def test_holm_can_reject_eight_significant_raw_tests(self):
        args = synthetic()
        for a in CONTROLS:
            errors(args[2], a, clustered(8, 7))
        result = judge.evaluate(*args)
        self.assertFalse(result["quality_gate"])
        for a in CONTROLS:
            c = result["comparisons"][a]
            self.assertTrue(c["gain_at_least_5pp"])
            self.assertEqual(c["one_sided_sign_p"], 1 / 256)
            self.assertEqual(c["holm_adjusted_p"], 1 / 32)
            self.assertFalse(c["control_pass"])

    def test_noncontrols_never_change_holm_or_gate(self):
        panel, roster, rows = synthetic(tuple(f"x{i}" for i in range(20)))
        for a in CONTROLS:
            errors(rows, a, clustered(9, 6))
        result = judge.evaluate(panel, roster, rows)
        self.assertTrue(result["quality_gate"])
        for a, c in result["comparisons"].items():
            if a in CONTROLS:
                self.assertEqual(c["holm_adjusted_p"], 1 / 64)
                self.assertTrue(c["in_holm_family"])
            else:
                self.assertFalse(c["in_holm_family"])
                self.assertNotIn("holm_adjusted_p", c)
                self.assertNotIn("control_pass", c)
        for i in range(10):
            errors(rows, f"x{i}", range(1024))
        changed = judge.evaluate(panel, roster, rows)
        self.assertTrue(changed["quality_gate"])
        for a in CONTROLS:
            self.assertEqual(result["comparisons"][a], changed["comparisons"][a])
        random.Random(54).shuffle(rows)
        self.assertEqual(judge.evaluate(panel, roster, rows), changed)


class InputTests(unittest.TestCase):
    def test_bad_panel_and_duplicate_digests(self):
        panel, roster, rows = synthetic()
        valid = panel["assess"]
        for bad in ([], {}, None, {"assess": valid[:-1]}, {"assess": valid + valid[:1]},
                    {"assess": [None] + valid[1:]}, {"assess": [[0, 1]] + valid[1:]}):
            with self.assertRaises(ValueError):
                judge.evaluate(bad, roster, rows)
        for i, value in ((0, -1), (0, False), (0, 0.0), (0, valid[1][0]), (1, 1), (1, True),
                         (1, 0.0), (1, 64), (1, -1), (2, "f"*63), (2, "g"*64),
                         (2, DIGESTS[1]), (2, DIGESTS[1].upper()), (2, [])):
            first = valid[0].copy()
            first[i] = value
            with self.subTest(field=i, value=value), self.assertRaises(ValueError):
                judge.evaluate({"assess": [first] + valid[1:]}, roster, rows)

    def test_bad_roster(self):
        panel, roster, rows = synthetic()
        arms, controls = roster["arms"], roster["controls"]
        for bad in (None, {}, dict(roster, extra=1), dict(roster, primary="other"),
                    dict(roster, controls=arms), dict(roster, controls=controls[:-1]),
                    dict(roster, controls=[controls[1]] + controls[1:]),
                    dict(roster, controls=[[]] + controls[1:]), dict(roster, arms=arms + [" "]),
                    dict(roster, arms=arms + [None]), dict(roster, arms=arms + arms[:1]),
                    dict(roster, arms=controls), dict(roster, arms=arms[1:])):
            with self.assertRaises(ValueError):
                judge.evaluate(panel, bad, rows)

    def test_bad_predictions_and_index_alignment(self):
        panel, roster, rows = synthetic()
        for bad in ([], rows[1:], rows[:-1], rows + rows[:1], [rows[1]] + rows[1:],
                    [None] + rows[1:], [{}] + rows[1:]):
            with self.assertRaises(ValueError):
                judge.evaluate(panel, roster, bad)
        cases = [dict(arm="unknown"), dict(arm=[]), dict(extra=1), dict(predicted=[]),
                 dict(indices=None), dict(indices=rows[0]["indices"][::-1])]
        for field in ("indices", "predicted"):
            xs = rows[0][field]
            for seq in (xs[:-1], xs + xs[:1], [False] + xs[1:], [0.0] + xs[1:],
                        ["0"] + xs[1:], [None] + xs[1:], [-1] + xs[1:]):
                cases.append({field: seq})
        cases += [dict(indices=[rows[0]["indices"][1]] + rows[0]["indices"][1:]),
                  dict(predicted=[64] + rows[0]["predicted"][1:])]
        for change in cases:
            with self.assertRaises(ValueError):
                judge.evaluate(panel, roster, [dict(rows[0], **change)] + rows[1:])

    def test_cli_and_corrupt_json(self):
        here = Path(__file__).resolve().parent
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, name) for name in ("panel.json", "roster.json", "predictions.jsonl")]
            for path, obj in zip(paths, args):
                raw = json.dumps(obj) if path.suffix == ".json" else "".join(
                    json.dumps(r) + "\n" for r in obj)
                path.write_text(raw, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "route_score.py", *paths],
                                      text=True, capture_output=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(json.loads(good.stdout), judge.evaluate(*args))
            self.assertEqual(run().stdout, good.stdout)
            for bad in ("", "\n", "{}", "{", "NaN", '{"arm":"a","arm":"b"}', "1e999"):
                paths[-1].write_text(bad, encoding="utf-8")
                error = run()
                self.assertEqual(error.returncode, 2)
                self.assertEqual(error.stdout, "")
                self.assertTrue(error.stderr)
                self.assertNotIn("Traceback", error.stderr)
            paths[-1].write_bytes(b"\xff")
            self.assertEqual(run().returncode, 2)


if __name__ == "__main__":
    unittest.main()
