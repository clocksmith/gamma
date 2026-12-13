"""Only synthetic inputs. Run python3 -B -m unittest -v test_signed."""
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import score_duel
import score_signed as judge

GROUPS = ("solo-S2", "solo-S4", "binding-S2", "binding-S4", "binding-S1")
RAW = ("svd_lora", "plain_lora")
QUANTIZED = ("int8_svd", "int8_plain")
WALSH = ("walsh512", "walsh1024", "walsh2048")
TRAIN = [(2, -2)] * 24
ZERO = [(0, 0)] * 16
SVD = [(1, 0)] * 8 + ZERO[8:]
PLAIN = [(1, 0)] * 7 + ZERO[7:]
CANDIDATE = [(1, 0)] * 12 + ZERO[12:]


def synthetic():
    data, fits, results, extras, keep = [], [], [], [], []
    for g in GROUPS:
        controls = ("fp16", "q16", "icl4", "icl8", "ridge", "contrast")
        controls += ("facts",) if g.startswith("solo") else ("role_ridge", "role_contrast", "focused")
        for split, n in (("fit", 24), ("val", 16)):
            for i in range(n):
                for side, gold in enumerate(("YES", "NO")):
                    key = dict(group=g, id=f"{split}-{i}-{side}")
                    data.append(dict(**key, pair=i, split=split, gold=gold))
                    if split == "fit":
                        for a in RAW:
                            for step in (0, 25):
                                fits.append(dict(**key, arm=a, step=step,
                                                 margin=TRAIN[i][side] if step else 0))
                    else:
                        for a in RAW + controls:
                            pairs = {"svd_lora": SVD, "plain_lora": PLAIN}.get(a, ZERO)
                            results.append(dict(**key, arm=a, margin=pairs[i][side]))
                        for a, pairs in zip(QUANTIZED, (SVD, PLAIN)):
                            extras.append(dict(**key, arm=a, margin=pairs[i][side]))
                    for a in WALSH:
                        pairs = TRAIN if split == "fit" else CANDIDATE
                        extras.append(dict(**key, arm=a, margin=pairs[i][side]))
        for i in range(16):
            label = "YES" if i % 2 == 0 else "NO"
            for arm in ("q16",) + RAW + QUANTIZED + WALSH:
                keep.append(dict(group=g, id=f"keep-{i:02d}", arm=arm, gold=label,
                                 margin=1 if label == "YES" or i == 15 else 0))
    return data, fits, results, extras, keep


def set_logit(rows, group, arm, uid, value, step=None):
    [match] = [r for r in rows if (r["group"], r["arm"], r["id"], r.get("step"))
               == (group, arm, uid, step)]
    match["margin"] = value


def set_pairs(rows, group, arm, pairs, step=None):
    split = "fit" if len(pairs) == 24 else "val"
    count = 0
    for r in rows:
        if (r["group"], r["arm"], r.get("step")) != (group, arm, step):
            continue
        kind, i, side = r["id"].split("-")
        if kind == split:
            r["margin"] = pairs[int(i)][int(side)]
            count += 1
    assert count == 2 * len(pairs)


def group_score(args, g=GROUPS[0]):
    return judge.evaluate(*args)["groups"][g]


class ReportTests(unittest.TestCase):
    def test_unchanged_duel_results_and_full_coverage(self):
        args = synthetic()
        self.assertEqual(list(map(len, args)), [400, 960, 1632, 1520, 640])
        original = score_duel.evaluate(*args[:3])
        result = judge.evaluate(*args)
        self.assertEqual(tuple(result["groups"]), GROUPS)
        self.assertTrue(result["blind_locked"])
        self.assertFalse(result["holdout_qualified"])
        self.assertFalse(result["claim_authorized"])
        self.assertIsNone(result["selected_arm"])
        for g, block in result["groups"].items():
            for name, items in original["groups"][g].items():
                for arm, value in items.items():
                    self.assertEqual(value, block[name][arm])
            self.assertTrue(block["either_raw_lora_fitted"])
            self.assertEqual(block["raw_lora_fitted"], {"svd_lora": True, "plain_lora": True})
            self.assertEqual(set(block["retention"]), {"q16", *RAW, *QUANTIZED, *WALSH})
            for a in WALSH:
                self.assertEqual(block["fit"][a]["ordered"], 24)
                self.assertAlmostEqual(block["fit"][a]["bce"], math.log1p(math.exp(-2)))
                self.assertEqual(block["validation"][a]["correct"], 28)
                self.assertEqual(block["validation"][a]["complete_pairs"], 12)
                self.assertEqual(block["validation"][a + "_offset"]["offset"], 0)
                self.assertEqual(len(block["validation"][a]["corrected_ids"]), 12)
                q = block["qualification"][a]
                self.assertTrue(q["stronger_control"])
                self.assertTrue(q["strict_screen"])
                self.assertEqual(set(block["walsh_comparisons"][a]),
                                 {"svd_lora", "plain_lora", "svd_lora_offset", "plain_lora_offset"})
                for ref, comp in block["walsh_comparisons"][a].items():
                    self.assertTrue(comp["local_edge"])
                    self.assertEqual(comp["wins"], 4 if ref.startswith("svd") else 5)
                    self.assertEqual(comp["losses"], 0)
            for a, ref in zip(QUANTIZED, RAW):
                self.assertEqual(block["quantization"][a]["reference_arm"], ref)
                for split in ("validation", "retention"):
                    fidelity = block["quantization"][a][split]
                    self.assertEqual(fidelity["changed_ids"], [])
                    self.assertEqual(fidelity["max_abs_logit_difference"], 0)
                    self.assertEqual(fidelity["correct"]["ratio"], 1)
        rng = random.Random(321)
        for rows in args:
            rng.shuffle(rows)
        self.assertEqual(judge.evaluate(*args), result)

    def test_fidelity_exact_case_pair_changes_zero_ties_and_minimum_ratio(self):
        args, g = synthetic(), GROUPS[0]
        set_logit(args[3], g, "int8_svd", "val-0-0", 0)
        set_logit(args[3], g, "int8_svd", "val-1-0", 2.5)
        set_logit(args[4], g, "int8_plain", "keep-00", 0)
        group = group_score(args)
        val = group["quantization"]["int8_svd"]["validation"]
        self.assertEqual(val["changed_ids"], ["val-0-0"])
        self.assertEqual(val["changed_logit_ids"], ["val-0-0", "val-1-0"])
        self.assertEqual(val["max_abs_logit_difference"], 1.5)
        self.assertEqual(val["changed_complete_pair_ids"], [0])
        self.assertEqual(val["lost_pair_ids"], [0])
        for key, denom in (("correct", 24), ("complete_pairs", 8)):
            self.assertEqual(val[key]["delta"], -1)
            self.assertEqual(val[key]["ratio"], (denom - 1) / denom)
            self.assertFalse(val[key]["at_least_98_percent"])
        self.assertEqual(group["quantization"]["int8_plain"]["retention"]["correct"]["delta"], -1)
        self.assertTrue(judge.relative(49, 50)["at_least_98_percent"])
        self.assertFalse(judge.relative(48, 50)["at_least_98_percent"])

    def test_undefined_ratios_and_equal_counts_different_predictions(self):
        args, g = synthetic(), GROUPS[1]
        set_pairs(args[2], g, "plain_lora", [(-1, 1)] * 16)
        set_logit(args[3], g, "int8_svd", "val-0-0", 0)
        set_logit(args[3], g, "int8_svd", "val-8-0", 1)
        q = group_score(args, g)["quantization"]
        for metric in ("correct", "complete_pairs"):
            self.assertIsNone(q["int8_plain"]["validation"][metric]["ratio"])
            self.assertIsNone(q["int8_plain"]["validation"][metric]["at_least_98_percent"])
            self.assertEqual(q["int8_svd"]["validation"][metric]["delta"], 0)
        self.assertEqual(q["int8_svd"]["validation"]["changed_ids"], ["val-0-0", "val-8-0"])
        self.assertEqual(q["int8_svd"]["validation"]["changed_complete_pair_ids"], [0, 8])


class ScreenTests(unittest.TestCase):
    def test_each_reference_can_independently_block(self):
        for arm in RAW:
            for use_offset in (False, True):
                with self.subTest(arm=arm, use_offset=use_offset):
                    args, g = synthetic(), GROUPS[0]
                    y = 3 if use_offset else -3
                    set_pairs(args[1], g, arm, [(4-y, -4-y)] * 24, step=25)
                    logits = [(p - 3, n - 3) for p, n in CANDIDATE] if use_offset else CANDIDATE
                    set_pairs(args[2], g, arm, logits)
                    block = group_score(args)
                    opponent = arm + ("_offset" if use_offset else "")
                    for a in WALSH:
                        comparisons = block["walsh_comparisons"][a]
                        self.assertEqual([k for k, v in comparisons.items() if not v["local_edge"]],
                                         [opponent])
                        q = block["qualification"][a]
                        self.assertTrue(q["stronger_control"])
                        self.assertFalse(q["strict_screen"])

    def test_local_edge_requires_both_counts_strictly_greater(self):
        pairs = [(0, 1), (2, 3), (4, 5)]
        for now, before in [({0, 1}, {0, 2}), ({0, 1, 2}, {0, 1})]:
            self.assertFalse(judge.compare_pairs(pairs, now, before)["local_edge"])
        self.assertTrue(judge.compare_pairs(pairs, {0, 1, 2}, {0, 2})["local_edge"])

    def test_retention_break_cannot_be_offset_by_a_fix_or_another_group(self):
        args, g, a = synthetic(), GROUPS[2], "walsh1024"
        set_logit(args[4], g, a, "keep-00", 0)
        set_logit(args[4], g, a, "keep-15", 0)
        groups = judge.evaluate(*args)["groups"]
        status = groups[g]["retention"][a]
        self.assertEqual(status["correct_delta"], 0)
        self.assertEqual(status["corrected_ids"], ["keep-15"])
        self.assertEqual(status["broken_ids"], ["keep-00"])
        self.assertEqual(status["breaks"], 1)
        for name, block in groups.items():
            for size in WALSH:
                self.assertIs(block["qualification"][size]["strict_screen"], (name, size) != (g, a))

    def test_stronger_control_is_required_without_lora_fit_requirement(self):
        args, g = synthetic(), GROUPS[0]
        for arm in RAW:
            set_pairs(args[1], g, arm, [(0, 0)] * 24, 25)
        block = group_score(args)
        self.assertFalse(block["either_raw_lora_fitted"])
        self.assertTrue(block["qualification"]["walsh512"]["strict_screen"])
        set_pairs(args[2], g, "facts", CANDIDATE)
        q = group_score(args)["qualification"]["walsh512"]
        self.assertTrue(q["development_signal"])
        self.assertFalse(q["stronger_control"])
        self.assertFalse(q["strict_screen"])
        self.assertTrue(q["strict_checks"]["all_four_local_edges"])

    def test_walsh_fit_offset_is_diagnostic_and_comparisons_are_raw(self):
        args, g = synthetic(), GROUPS[-1]
        a = "walsh2048"
        set_pairs(args[3], g, a, [(1, -7)] * 24)
        set_pairs(args[3], g, a, [(p-3, n-3) for p, n in CANDIDATE])
        block = group_score(args, g)
        self.assertEqual(block["validation"][a + "_offset"]["offset"], 3)
        self.assertEqual(block["validation"][a + "_offset"]["complete_pairs"], 12)
        self.assertEqual(block["validation"][a]["complete_pairs"], 0)
        self.assertTrue(block["qualification"][a]["training_pass"])
        self.assertFalse(block["qualification"][a]["strict_screen"])
        self.assertFalse(block["walsh_comparisons"][a]["svd_lora"]["local_edge"])
        set_pairs(args[3], g, a, CANDIDATE)
        set_logit(args[3], g, a, "val-0-0", 0)
        comp = group_score(args, g)["walsh_comparisons"][a]["svd_lora"]
        self.assertEqual(comp["broken_ids"], ["val-0-0"])
        self.assertEqual(comp["corrected_ids"], ["val-10-0", "val-11-0", "val-8-0", "val-9-0"])
        self.assertEqual(comp["wins"], 4)
        self.assertEqual(comp["losses"], 1)


class InputTests(unittest.TestCase):
    def test_duel_rejections_preserved(self):
        for index in (0, 1, 2):
            args = synthetic()
            args[index].pop()
            with self.assertRaises(ValueError):
                judge.evaluate(*args)
        args = synthetic()
        set_logit(args[1], GROUPS[0], "plain_lora", "fit-0-0", math.nextafter(0, 1), 0)
        with self.assertRaisesRegex(ValueError, "step-0 fit margins differ"):
            judge.evaluate(*args)

    def test_bad_extra_logits_and_coverage(self):
        args = synthetic()
        for idx in (3, 4):
            rows = args[idx]
            malformed = [rows[1:], rows[:-1], rows + rows[:1], [rows[-1]] + rows[1:],
                         [None] + rows[1:], [r for r in rows if r["arm"] != "walsh2048"]]
            changes = [dict(group=[]), dict(group="unknown"), dict(id="bad"), dict(id=[]),
                       dict(arm="unknown"), dict(arm=[]), dict(step=25), dict(margin=None),
                       dict(margin="1"), dict(margin=False), dict(margin=math.inf),
                       dict(margin=-math.inf), dict(margin=math.nan), dict(margin=10**400)]
            if idx == 3:
                changes.extend([dict(arm="int8_plain"), dict(arm="svd_lora"), dict(gold="YES")])
                malformed += [[r for r in rows if not (r["arm"] == "walsh512" and
                                                        r["id"].startswith("fit-"))]]
            else:
                changes.extend([dict(id="keep-0"), dict(id="keep-16"), dict(gold="yes"),
                                dict(gold="NO"), dict(gold=[]), dict(arm="fp16")])
                malformed.append([{k: v for k, v in rows[0].items() if k != "gold"}] + rows[1:])
            malformed += [[dict(rows[0], **change)] + rows[1:] for change in changes]
            for n, bad in enumerate(malformed):
                modified = list(args)
                modified[idx] = bad
                with self.subTest(idx=idx, case=n), self.assertRaises(ValueError):
                    judge.evaluate(*modified)

    def test_retention_identity_including_gold_across_groups(self):
        args = synthetic()
        set_logit(args[4], GROUPS[-1], "q16", "keep-00", math.nextafter(1, 2))
        with self.assertRaisesRegex(ValueError, "Q16 margins differ"):
            judge.evaluate(*args)
        args = synthetic()
        for r in args[4]:
            if r["group"] == GROUPS[-1] and r["id"] == "keep-00":
                r["gold"] = "NO"
        with self.assertRaisesRegex(ValueError, "conflicting retention gold"):
            judge.evaluate(*args)

    def test_exact_cli_and_invalid_json(self):
        here = Path(__file__).resolve().parent
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, name) for name in
                     ("manifest.json", "fits.jsonl", "results.jsonl", "predictions.jsonl", "retention.jsonl")]
            for path, obj in zip(paths, args):
                raw = json.dumps(obj) if path.suffix == ".json" else "".join(
                    json.dumps(r) + "\n" for r in obj)
                path.write_text(raw, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "score_signed.py", *paths],
                                      text=True, capture_output=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(good.stdout, run().stdout)
            self.assertEqual(json.loads(good.stdout), judge.evaluate(*args))
            for broken in ("", " ", "\n", "{", "NaN", '{"id":1,"id":2}',
                           '{"group":"solo-S2","id":"keep-00","arm":"q16","margin":1e999,"gold":"YES"}'):
                paths[-1].write_text(broken, encoding="utf-8")
                error = run()
                self.assertEqual(error.returncode, 2)
                self.assertEqual(error.stdout, "")
                self.assertTrue(error.stderr)
                self.assertNotIn("Traceback", error.stderr)


if __name__ == "__main__":
    unittest.main()
