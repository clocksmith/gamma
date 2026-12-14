"""Synthetic paired development tests. Run python3 -B -m unittest -v test_joint."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import joint_score as joint
import route_score as base


HERE = Path(__file__).resolve().parent
CONTROLS = ("adam4", "adam8", "warm4", "warm8", "rr4", "rr8", "half4", "byte8")
NEW = ("FQ01", "FQ_raw", "E8")
PRIMARY = ("BF01", "FQ01")
DIGESTS = [hashlib.sha256(f"joint fixture {i}".encode()).hexdigest() for i in range(1024)]


def synthetic():
    indices = [(19 * i) % 1051 for i in range(1024)]
    gold = [i % 64 for i in range(1024)]
    panel = {"assess": [[idx, y, h] for idx, y, h in zip(indices, gold, DIGESTS)],
             "ignored": ["synthetic"]}
    roster = {"arms": ["BF01", *CONTROLS, "extra"], "primary": "BF01", "controls": list(CONTROLS)}

    def record(arm):
        return {"arm": arm, "indices": indices.copy(), "predicted": gold.copy()}

    args = panel, roster, [record(a) for a in roster["arms"]], [record(a) for a in NEW]
    for a in CONTROLS:
        wrong(args, a, range(52))
    return args


def wrong(args, arm, errors):
    [row] = [r for r in args[2] + args[3] if r["arm"] == arm]
    misses = set(errors)
    row["predicted"] = [(i + int(i in misses)) % 64 for i in range(1024)]


def clustered(classes, mistakes):
    return [64 * k + c for k in range(mistakes) for c in range(classes)]


class JointTests(unittest.TestCase):
    def test_original_integrity_and_consistent_raw_statistics(self):
        expected = {
            "route_score.py": "007b5ff9c294776bf563409b025de354393f757b2dc02448b39f706e59461c58",
            "test_routes.py": "6b64f019901b7b62a7b40250c19e3441f9723b9a2fa2d118c98a0002757fa695",
        }
        for filename, digest in expected.items():
            self.assertEqual(hashlib.sha256((HERE / filename).read_bytes()).hexdigest(), digest)
        args = synthetic()
        old = base.evaluate(*args[:3])
        result = joint.evaluate(*args)
        for a in old["arms"]:
            self.assertEqual(result["arms"][a], old["arms"][a])
        for a, contrast in old["comparisons"].items():
            for key, value in contrast.items():
                if key not in ("holm_adjusted_p", "holm_adjusted_p_exact", "holm_at_most_0_025",
                               "control_pass"):
                    self.assertEqual(result["comparisons"]["BF01"][a][key], value)

    def test_one_family_can_reject_both_split_passes(self):
        args = synthetic()
        for a in CONTROLS:
            wrong(args, a, clustered(9, 6))
        self.assertTrue(base.evaluate(*args[:3])["quality_gate"])
        result = joint.evaluate(*args)
        self.assertEqual(result["holm_family_size"], 16)
        self.assertEqual(result["quality_gate"], {"BF01": False, "FQ01": False})
        for p in PRIMARY:
            for a in CONTROLS:
                comp = result["comparisons"][p][a]
                self.assertEqual(comp["one_sided_sign_p_exact"], "1/512")
                self.assertEqual(comp["holm_adjusted_p_exact"], "1/32")
                self.assertTrue(comp["gain_at_least_5pp"])
                self.assertFalse(comp["holm_at_most_0_025"])

    def test_two_blocks_of_ties_are_ranked_together(self):
        args = synthetic()
        for a in CONTROLS:
            wrong(args, a, clustered(9, 6) + list(range(9, 17)))
        wrong(args, "FQ01", range(9, 17))
        result = joint.evaluate(*args)
        self.assertEqual(result["quality_gate"], {"BF01": True, "FQ01": True})
        for a in CONTROLS:
            self.assertEqual(result["comparisons"]["BF01"][a]["holm_adjusted_p"], 16 / 2**17)
            self.assertEqual(result["comparisons"]["FQ01"][a]["holm_adjusted_p"], 8 / 2**9)

    def test_mixed_gates_and_direction_each_way(self):
        for weaker, stronger in (PRIMARY, PRIMARY[::-1]):
            args = synthetic()
            wrong(args, weaker, [0])
            result = joint.evaluate(*args)
            self.assertEqual(result["quality_gate"], {weaker: False, stronger: True})
            weaker_vs = result["comparisons"][weaker]
            stronger_vs = result["comparisons"][stronger]
            self.assertEqual(weaker_vs[stronger]["broken"], 1)
            self.assertEqual(weaker_vs[stronger]["corrected"], 0)
            self.assertEqual(weaker_vs[stronger]["accuracy_difference_pp"], -100 / 1024)
            self.assertEqual(stronger_vs[weaker]["corrected"], 1)
            self.assertEqual(stronger_vs[weaker]["broken"], 0)
            self.assertEqual(stronger_vs[weaker]["accuracy_difference_pp"], 100 / 1024)
            self.assertEqual(weaker_vs[stronger]["one_sided_sign_p"], 1)
            self.assertEqual(stronger_vs[weaker]["one_sided_sign_p"], .5)
            for a in CONTROLS:
                self.assertTrue(weaker_vs[a]["holm_at_most_0_025"])
                self.assertFalse(weaker_vs[a]["gain_at_least_5pp"])
                self.assertTrue(stronger_vs[a]["control_pass"])

    def test_failing_p_alone_blocks_only_one_primary(self):
        args = synthetic()
        for a in CONTROLS:
            wrong(args, a, clustered(5, 11) + list(range(5, 30)))
        wrong(args, "FQ01", range(5, 30))
        result = joint.evaluate(*args)
        self.assertEqual(result["quality_gate"], {"BF01": True, "FQ01": False})
        for a in CONTROLS:
            c = result["comparisons"]["FQ01"][a]
            self.assertTrue(c["gain_at_least_5pp"])
            self.assertFalse(c["holm_at_most_0_025"])

    def test_pairwise_coverage_and_noncontrols(self):
        args = synthetic()
        result = joint.evaluate(*args)
        names = set(args[1]["arms"]) | set(NEW)
        self.assertEqual(set(result["arms"]), names)
        self.assertEqual(set(result["comparisons"]), set(PRIMARY))
        for p in PRIMARY:
            comparisons = result["comparisons"][p]
            self.assertEqual(set(comparisons), names - {p})
            for a, c in comparisons.items():
                self.assertIs(c["in_holm_family"], a in CONTROLS)
                self.assertEqual("control_pass" in c, a in CONTROLS)
                self.assertEqual("holm_adjusted_p" in c, a in CONTROLS)
                if a not in CONTROLS:
                    self.assertEqual(c["classes_tied"], 64)
                    self.assertEqual(c["one_sided_sign_p"], 1)
        for a in ("extra", "FQ_raw", "E8"):
            wrong(args, a, range(1024))
        changed = joint.evaluate(*args)
        self.assertEqual(changed["quality_gate"], result["quality_gate"])
        for p in PRIMARY:
            for a in CONTROLS:
                self.assertEqual(changed["comparisons"][p][a], result["comparisons"][p][a])

    def test_independent_holm_formula_and_deterministic_input_order(self):
        args = synthetic()
        for i, a in enumerate(CONTROLS):
            wrong(args, a, clustered(5 + 2*i, 6))
        wrong(args, "FQ01", [0, 1, 2, 3, 20, 23])
        result = joint.evaluate(*args)
        family = {(p, a): Fraction(result["comparisons"][p][a]["one_sided_sign_p_exact"])
                  for p in PRIMARY for a in CONTROLS}
        for (p, a), value in family.items():
            expected = max(x * sum(y >= x for y in family.values())
                           for x in family.values() if x <= value)
            self.assertEqual(Fraction(result["comparisons"][p][a]["holm_adjusted_p_exact"]),
                             min(1, expected))
        rng = random.Random(630)
        for seq in (args[1]["arms"], args[1]["controls"], args[2], args[3]):
            rng.shuffle(seq)
        self.assertEqual(joint.evaluate(*args), result)


class InputTests(unittest.TestCase):
    def test_extra_missing_duplicate_swapped_and_reused_names(self):
        panel, roster, rows, extra = synthetic()
        for bad in ([], extra[:-1], extra[1:], extra + extra[:1], [extra[1]] + extra[1:],
                    [rows[0]] + extra[1:], [None] + extra[1:], [{}] + extra[1:],
                    extra + [dict(extra[0], arm="not_allowed")]):
            with self.assertRaises(ValueError):
                joint.evaluate(panel, roster, rows, bad)
        for name in NEW:
            modified = dict(roster, arms=roster["arms"] + [name])
            with self.assertRaisesRegex(ValueError, "already in original roster"):
                joint.evaluate(panel, modified, rows + [dict(rows[0], arm=name)], extra)
        with self.assertRaises(ValueError):
            joint.evaluate(panel, roster, [extra[0]] + rows[1:], [rows[0]] + extra[1:])

    def test_additional_rows_are_checked_in_exact_panel_order(self):
        panel, roster, rows, extra = synthetic()
        first = extra[0]
        changes = [dict(arm="unknown"), dict(arm=[]), dict(unexpected=1),
                   dict(indices=first["indices"][::-1]), dict(predicted=None)]
        for field in ("indices", "predicted"):
            original = first[field]
            for seq in (original[1:], original + original[:1], [False] + original[1:],
                        [0.0] + original[1:], ["0"] + original[1:], [-1] + original[1:]):
                changes.append({field: seq})
        changes += [dict(predicted=[64] + first["predicted"][1:]),
                    dict(indices=[first["indices"][1]] + first["indices"][1:])]
        for patch in changes:
            with self.assertRaises(ValueError):
                joint.evaluate(panel, roster, rows, [dict(first, **patch)] + extra[1:])

    def test_original_checks_still_apply(self):
        panel, roster, rows, extra = synthetic()
        for bad in (rows[1:], rows + rows[:1], rows + extra):
            with self.assertRaises(ValueError):
                joint.evaluate(panel, roster, bad, extra)
        for bad in (dict(roster, primary="FQ01"), dict(roster, controls=roster["controls"][1:])):
            with self.assertRaises(ValueError):
                joint.evaluate(panel, bad, rows, extra)
        panel["assess"][0][2] = panel["assess"][1][2]
        with self.assertRaises(ValueError):
            joint.evaluate(panel, roster, rows, extra)

    def test_exact_cli_and_corruption(self):
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            paths = [Path(tmp, name) for name in
                     ("panel.json", "roster.json", "predictions.jsonl", "additional.jsonl")]
            for path, obj in zip(paths, args):
                raw = json.dumps(obj) if path.suffix == ".json" else "".join(
                    json.dumps(r) + "\n" for r in obj)
                path.write_text(raw, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", HERE / "joint_score.py", *paths],
                                      capture_output=True, text=True, check=False)

            ok = run()
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(ok.stderr, "")
            self.assertEqual(json.loads(ok.stdout), joint.evaluate(*args))
            self.assertEqual(ok.stdout, run().stdout)
            for raw in (b"", b"\n", b"{}", b"{", b"NaN", b'{"arm":"a","arm":"b"}', b"\xff"):
                paths[-1].write_bytes(raw)
                err = run()
                self.assertEqual(err.returncode, 2)
                self.assertEqual(err.stdout, "")
                self.assertTrue(err.stderr)
                self.assertNotIn("Traceback", err.stderr)


if __name__ == "__main__":
    unittest.main()
