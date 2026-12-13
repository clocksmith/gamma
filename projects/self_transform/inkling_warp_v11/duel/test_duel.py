"""Synthetic-only tests. Run python3 -B -m unittest -v test_duel."""
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import score_duel as judge


GROUPS = ("solo-S2", "solo-S4", "binding-S2", "binding-S4", "binding-S1")
ADAPTERS = ("svd_lora", "plain_lora")
BASE = ("fp16", "q16", "icl4", "icl8", "ridge", "contrast")
ZERO = [(0, 0)] * 16
REFERENCE = [(1, 0)] * 5 + [(3, 2)] + [(0, 0)] * 7 + [(-1, 1)] * 3
END = [(1, 0)] * 8 + [(3, 2)] * 2 + [(0, 0)] * 6
TRAIN = [(2, -2)] * 22 + [(0, 0)] * 2


def untrained(group):
    return BASE + (("facts",) if group in GROUPS[:2]
                   else ("role_ridge", "role_contrast", "focused"))


def synthetic():
    """Two adapters at the exact 22-ordered and +4/+3/+6 boundaries."""
    data, fit, results = [], [], []
    for g in GROUPS:
        for split, n in (("fit", 24), ("val", 16)):
            for i in range(n):
                for side, label in enumerate(("YES", "NO")):
                    # IDs intentionally recur in different groups.
                    uid = f"{split}-{i}-{side}"
                    data.append(dict(group=g, id=uid, pair=i, split=split, gold=label))
                    if split == "fit":
                        for a in ADAPTERS:
                            for step in (0, 25):
                                fit.append(dict(group=g, id=uid, arm=a, step=step,
                                                margin=TRAIN[i][side] if step else 0))
                    else:
                        for a in ADAPTERS + untrained(g):
                            pairs = END if a in ADAPTERS else REFERENCE if a in ("fp16", "q16") else ZERO
                            results.append(dict(group=g, id=uid, arm=a, margin=pairs[i][side]))
    return data, fit, results


def replace(args, group, arm, pairs, step=None):
    rows = args[2] if step is None else args[1]
    count = 0
    for row in rows:
        if (row["group"], row["arm"], row.get("step")) == (group, arm, step):
            _, i, side = row["id"].split("-")
            row["margin"] = pairs[int(i)][int(side)]
            count += 1
    assert count == 2 * len(pairs)


def group_report(args, group=GROUPS[0]):
    return judge.evaluate(*args)["groups"][group]


class MetricsTests(unittest.TestCase):
    def test_threshold_brute_force_and_ties(self):
        pairs = [(0, 1), (2, 3), (4, 5)]
        for scores in itertools.product((-1, 0, 1), repeat=6):
            metrics = judge.metrics(pairs, scores)
            wins = []
            for threshold in (-2, -1, -.5, 0, .5, 1, 2):
                votes = [m > threshold for m in scores]
                complete = sum(votes[i:i+2] == [True, False] for i in (0, 2, 4))
                wins.append(complete)
                if threshold == 0:
                    self.assertEqual(metrics["complete_pairs"], complete)
                    self.assertEqual(metrics["correct"], sum(votes[i] == (i % 2 == 0) for i in range(6)))
            self.assertEqual(metrics["increasing_ceiling"], max(wins))
            self.assertEqual(metrics["ordered"], sum(scores[p] > scores[n] for p, n in pairs))
            self.assertEqual(metrics["ordered"] + metrics["tied"] + metrics["reversed"], 3)

    def test_stable_ce_and_intercept(self):
        pairs = [(0, 1)] * 24
        for value in (1000, 1e308, sys.float_info.max):
            self.assertEqual(judge.bce(pairs, [value, -value]), 0)
            self.assertEqual(judge.bce(pairs, [-value, value]), value)
        self.assertEqual(judge.bce(pairs, [0, 0]), math.log(2))
        self.assertAlmostEqual(judge.fit_offset([1000] * 24 + [-1000] * 18 + [-3000] * 6),
                               .5 * math.log(4/3), places=12)
        xs = [-8, -7, -6, 1, 2, 9, 14, 14] * 6
        b = judge.fit_offset(xs)
        self.assertAlmostEqual(sum(1 / (1 + math.exp(-m-b)) for m in xs), 24, places=12)
        self.assertEqual(judge.fit_offset(xs[::-1]), b)
        self.assertEqual(judge.fit_offset([2] * 48), -2)

    def test_all_groups_arms_and_order(self):
        args = synthetic()
        self.assertEqual(list(map(len, args)), [400, 960, 1632])
        report = judge.evaluate(*args)
        self.assertTrue(report["blind_locked"])
        self.assertFalse(report["holdout_qualified"])
        self.assertEqual(tuple(report["groups"]), GROUPS)
        for g, group in report["groups"].items():
            self.assertEqual(set(group["validation"]), set(ADAPTERS + untrained(g)) |
                             {"q16_offset", "svd_lora_offset", "plain_lora_offset"})
            self.assertEqual(set(group["benchmarks"]["untrained_arms"]), set(untrained(g)) | {"q16_offset"})
            self.assertEqual(group["benchmarks"]["q16_ordered"], 6)
            self.assertEqual(group["benchmarks"]["base_increasing_ceiling"]["value"], 5)
            self.assertEqual(group["benchmarks"]["offset_icl_correct"]["value"], 18)
            for a in ADAPTERS:
                start, end = group["fit"][a]["0"], group["fit"][a]["25"]
                self.assertAlmostEqual(start["bce"], math.log(2))
                self.assertEqual(start["complete_pairs"], 0)
                self.assertEqual(end["ordered"], 22)
                self.assertEqual(end["complete_pairs"], 22)
                self.assertLess(end["bce"], .35)
                val = group["validation"][a]
                self.assertEqual((val["correct"], val["complete_pairs"], val["ordered"]), (24, 8, 10))
                self.assertEqual(set(val["corrected_ids"]), {"val-5-1", "val-6-0", "val-7-0",
                                 "val-8-0", "val-9-0", "val-13-1", "val-14-1", "val-15-1"})
                self.assertEqual(set(val["broken_ids"]), {"val-8-1", "val-9-1"})
                q = group["qualification"][a]
                self.assertEqual(q["gains"]["ordered_vs_q16"], 4)
                self.assertEqual(q["gains"]["complete_vs_base_ceiling"], 3)
                self.assertEqual(q["gains"]["correct_vs_offset_icl"], 6)
                self.assertTrue(q["training_pass"])
                self.assertTrue(q["development_signal"])
                self.assertTrue(q["stronger_control"])
        rng = random.Random(51)
        for rows in args:
            rng.shuffle(rows)
        self.assertEqual(judge.evaluate(*args), report)

    def test_offset_uses_stage_specific_unlabelled_fit_only(self):
        args, g = synthetic(), GROUPS[1]
        for arm in ADAPTERS:
            replace(args, g, arm, [(5, -1)] * 24, 0)
        replace(args, g, "svd_lora", [(1, -7)] * 24, 25)
        replace(args, g, "plain_lora", [(6, -2)] * 24, 25)
        before = group_report(args, g)
        expected = {"q16_offset": (-2, 0), "svd_lora_offset": (3, 25), "plain_lora_offset": (-2, 25)}
        for a, (b, step) in expected.items():
            val = before["validation"][a]
            self.assertEqual(val["offset"], b)
            self.assertEqual(val["fit_step"], step)
        for r in args[0]:
            if r["group"] == g and r["split"] == "fit":
                r["gold"] = "NO" if r["gold"] == "YES" else "YES"
        after = group_report(args, g)
        self.assertEqual(before["validation"], after["validation"])
        for r in args[2]:
            if r["group"] == g:
                r["margin"] += 50
        changed = group_report(args, g)
        for arm in expected:
            self.assertEqual(after["validation"][arm]["offset"], changed["validation"][arm]["offset"])


class GateTests(unittest.TestCase):
    def test_fit_order_failure_no_pooling_or_arm_selection(self):
        args, g = synthetic(), GROUPS[-1]
        replace(args, g, "plain_lora", [(2, -2)] * 21 + [(0, 0)] * 3, 25)
        groups = judge.evaluate(*args)["groups"]
        for group, result in groups.items():
            for arm, decision in result["qualification"].items():
                expected = (group, arm) != (g, "plain_lora")
                self.assertTrue(decision["training_checks"]["bce_below_0_35"])
                self.assertIs(decision["training_pass"], expected)
                self.assertIs(decision["development_signal"], expected)
                self.assertIs(decision["stronger_control"], expected)

    def test_bce_boundary_is_strict(self):
        for delta in (-1e-7, 0, 1e-7):
            args = synthetic()
            value = -math.log(math.expm1(.35)) + delta
            replace(args, GROUPS[0], "svd_lora", [(value, -value)] * 24, 25)
            group = group_report(args)
            q = group["qualification"]["svd_lora"]
            self.assertTrue(q["training_checks"]["ordered_at_least_22"])
            if delta == 0:
                self.assertEqual(group["fit"]["svd_lora"]["25"]["bce"], .35)
            self.assertEqual(q["training_pass"], delta > 0)
            self.assertEqual(q["development_signal"], delta > 0)

    def test_each_signal_gain_required(self):
        for name in ("ordered_gain_at_least_4", "complete_gain_at_least_3", "correct_gain_at_least_6"):
            args, g = synthetic(), GROUPS[0]
            if name.startswith("ordered"):
                replace(args, g, "svd_lora", END[:9] + ZERO[:7])
            elif name.startswith("complete"):
                # Six ordered, disjoint from zero, but all reachable at threshold two.
                replace(args, g, "fp16", [(3, 2)] * 6 + ZERO[6:])
            else:
                replace(args, g, "icl8", [(1, 0)] * 3 + ZERO[3:])
            q = group_report(args)["qualification"]["svd_lora"]
            self.assertEqual([k for k, ok in q["signal_checks"].items() if not ok], [name])
            self.assertFalse(q["development_signal"])
            self.assertFalse(q["stronger_control"])

    def test_raw_threshold_only_even_if_adjustment_reverses_outcome(self):
        args, g = synthetic(), GROUPS[0]
        for a in ADAPTERS:
            replace(args, g, a, [(1, -7)] * 24, 25)
        replace(args, g, "plain_lora", [(p - 3, n - 3) for p, n in END])
        group = group_report(args)
        for a, raw_pass in (("svd_lora", True), ("plain_lora", False)):
            raw, adj = group["validation"][a], group["validation"][a + "_offset"]
            self.assertEqual(raw["complete_pairs"], 8 if raw_pass else 0)
            self.assertEqual(adj["complete_pairs"], 0 if raw_pass else 8)
            q = group["qualification"][a]
            self.assertTrue(q["training_pass"])
            self.assertIs(q["development_signal"], raw_pass)
            self.assertIs(q["stronger_control"], raw_pass)

    def test_stronger_rule_rejects_completion_ties_for_extra_controls(self):
        for g, a in ((GROUPS[0], "facts"), (GROUPS[0], "ridge"), (GROUPS[1], "contrast"),
                     (GROUPS[2], "role_ridge"), (GROUPS[3], "role_contrast"), (GROUPS[4], "focused")):
            args = synthetic()
            replace(args, g, a, [(1, 0)] * 8 + [(-1, 1)] * 8)
            group = group_report(args, g)
            self.assertEqual(group["benchmarks"]["untrained_complete"]["arms"], [a])
            for q in group["qualification"].values():
                self.assertTrue(q["development_signal"])
                self.assertTrue(q["stronger_checks"]["strictly_more_correct"])
                self.assertFalse(q["stronger_control"])

    def test_stronger_correct_tie_by_different_control(self):
        args, g = synthetic(), GROUPS[3]
        replace(args, g, "svd_lora", [(1, 0)] * 9 + [(3, 2)] + ZERO[:5] + [(-1, 1)])
        replace(args, g, "role_contrast", [(1, 0)] * 8 + ZERO[:8])
        q = group_report(args, g)["qualification"]["svd_lora"]
        self.assertTrue(q["development_signal"])
        self.assertTrue(q["stronger_checks"]["strictly_more_complete"])
        self.assertFalse(q["stronger_checks"]["strictly_more_correct"])
        self.assertFalse(q["stronger_control"])


class NegativeInputTests(unittest.TestCase):
    def test_initial_fit_identity_exact_per_id(self):
        for original, mismatch in [(0, math.nextafter(0, 1)), (2**53, 2**53 + 1)]:
            args = synthetic()
            for row in args[1]:
                if row["step"] == 0 and row["group"] == GROUPS[2] and row["id"] == "fit-3-1":
                    row["margin"] = mismatch if row["arm"] == "plain_lora" else original
            with self.assertRaisesRegex(ValueError, "step-0 fit margins differ"):
                judge.evaluate(*args)

    def test_invalid_manifest(self):
        data, fit, val = synthetic()
        for bad in (None, {}, data[:-1], data[1:], [data[1]] + data[1:],
                    [r for r in data if r["group"] != GROUPS[-1]]):
            with self.assertRaises(ValueError):
                judge.evaluate(bad, fit, val)
        for patch in (dict(group="binding-S3"), dict(id=" "), dict(id=[]), dict(id="val-0-0"),
                      dict(pair=False), dict(pair=24), dict(pair=-1), dict(pair=0.0),
                      dict(split="train"), dict(gold="NO"), dict(gold="yes"), dict(extra=1)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                judge.evaluate([dict(data[0], **patch)] + data[1:], fit, val)
        data[48]["pair"] = 16
        with self.assertRaises(ValueError):
            judge.evaluate(data, fit, val)

    def test_missing_extra_mixed_duplicate_and_nonfinite(self):
        args = synthetic()
        for idx in (1, 2):
            rows = args[idx]
            bad = [rows[1:], rows[:-1], rows + rows[:1], [rows[-1]] + rows[1:],
                   [None] + rows[1:], [r for r in rows if r["arm"] != "svd_lora"]]
            patches = [dict(group="unknown"), dict(group=[]), dict(id=[]), dict(id="unknown"),
                       dict(arm="unknown"), dict(extra=1), dict(margin="1"), dict(margin=True),
                       dict(margin=-math.inf), dict(margin=math.inf), dict(margin=math.nan),
                       dict(margin=10**400)]
            if idx == 1:
                patches += [dict(arm="fp16"), dict(id="val-0-0"), dict(step=False),
                            dict(step=0.0), dict(step=3)]
                bad += [[r for r in rows if r["step"] != step] for step in (0, 25)]
            else:
                patches += [dict(step=25), dict(id="fit-0-0"), dict(arm="role_contrast")]
            bad += [[dict(rows[0], **patch)] + rows[1:] for patch in patches]
            for n, invalid in enumerate(bad):
                modified = list(args)
                modified[idx] = invalid
                with self.subTest(idx=idx, case=n), self.assertRaises(ValueError):
                    judge.evaluate(*modified)

    def test_group_specific_arms_mandatory_and_exclusive(self):
        data, fit, val = synthetic()
        for group in GROUPS:
            extras = ("facts",) if group in GROUPS[:2] else ("role_ridge", "role_contrast", "focused")
            for arm in extras:
                bad = [r for r in val if r["group"] != group or r["arm"] != arm]
                with self.assertRaises(ValueError):
                    judge.evaluate(data, fit, bad)
            for arm in (("focused", "role_ridge", "role_contrast") if group in GROUPS[:2] else ("facts",)):
                extra = dict(group=group, id="val-0-0", arm=arm, margin=1)
                with self.assertRaises(ValueError):
                    judge.evaluate(data, fit, val + [extra])

    def test_cli(self):
        here = Path(__file__).resolve().parent
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, name) for name in ("manifest.json", "fits.jsonl", "results.jsonl")]
            for path, obj in zip(paths, args):
                raw = json.dumps(obj) if path.suffix == ".json" else "".join(
                    json.dumps(r) + "\n" for r in obj)
                path.write_text(raw, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "score_duel.py", *paths],
                                      capture_output=True, text=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(good.stdout, run().stdout)
            report = json.loads(good.stdout)
            self.assertEqual(report, judge.evaluate(*args))
            self.assertEqual(tuple(report["groups"]), GROUPS)
            for broken in ("", "\n", "{", "NaN", '{"id":"a","id":"a"}',
                           '{"group":"solo-S2","id":"val-0-0","arm":"facts","margin":1e999}'):
                paths[-1].write_text(broken, encoding="utf-8")
                error = run()
                self.assertEqual(error.returncode, 2)
                self.assertEqual(error.stdout, "")
                self.assertTrue(error.stderr)
                self.assertNotIn("Traceback", error.stderr)


if __name__ == "__main__":
    unittest.main()
