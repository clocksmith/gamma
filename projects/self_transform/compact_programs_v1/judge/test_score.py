"""Synthetic fixtures only. Run with python3 -m unittest -v in this directory."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import score


def fixture():
    # Exactly 400 positions per sentence. Each position has weight 0.25 pp.
    cases = {}
    policies = {arm: [0] * 729 for arm in score.ARMS}
    for index, lang in enumerate(("en", "de", "es")):
        offset = 10 * index
        x = [offset] * 3 + [offset+1] + [offset+2] * 2 + [offset+3] * 4 + [728] * 390
        y = [1] * 6 + [0] * 394
        cases[lang] = [
            dict(id=f"{1000*index+i:064x}", x=x.copy(), y=y.copy()) for i in range(384)
        ]
        if index:
            policies[lang + "_fixed"][offset] = 1
            policies[lang + "_program"][offset:offset+2] = [1, 1]
            policies[lang + "_adapter"][offset:offset+3] = [1] * 3
            policies[lang + "_program"][3] = 26
            policies[lang + "_program"][32-offset] = 2
    return cases, policies


class TestScorer(unittest.TestCase):
    def test_cli_exact_thresholds(self):
        cases, policies = fixture()
        with TemporaryDirectory(dir=Path(__file__).parent) as directory:
            root = Path(directory)
            a, b, out = [root / name for name in ("cases.json", "policies.json", "verdict.json")]
            a.write_text(json.dumps(cases))
            b.write_text(json.dumps(policies))
            subprocess.run([sys.executable, Path(score.__file__), a, b, out], check=True)
            report = json.loads(out.read_text())
            paired = json.loads((root / "transitions.json").read_text())["by_language"]
        self.assertTrue(report["overall_pass"])
        for lang in cases:
            self.assertEqual(set(report["scores"][lang]), set(policies))
            for arm in policies:
                s = report["scores"][lang][arm]
                self.assertEqual(s["total"], 400 * 384)
                self.assertEqual(sum(sum(r[4:]) for r in paired[lang][arm]), 400 * 384)
                self.assertAlmostEqual(s["accuracy"], s["correct"] / s["total"])
        for lang, other in [("de", "es"), ("es", "de")]:
            checks = report["gates"][lang]
            self.assertEqual(checks[lang]["base"]["lower_pp"], 1)
            self.assertEqual(checks[lang][lang + "_fixed"]["lower_pp"], 0.25)
            self.assertEqual(checks[lang][lang + "_adapter"]["delta_pp"], -0.5)
            self.assertEqual(checks["en"]["base"]["delta_pp"], -1)
            arm = lang + "_program"
            self.assertEqual(report["scores"][lang][arm]["corrected"], 1536)
            self.assertEqual(report["scores"]["en"][arm]["regressed"], 1536)
            self.assertEqual(report["scores"][other][arm]["wrong_to_wrong"], 768)
            self.assertEqual(report["scores"][other][arm]["unchanged"], 398 * 384)
        self.assertIn([22, 1, 0, 2, 0, 0, 768, 0], paired["es"]["de_program"])

    def test_failed_margins_on_target_and_each_other_language(self):
        cases, policies = fixture()
        policies["de_program"][11] = 0
        policies["de_program"][20] = 1
        policies["de_program"][23] = 2
        policies["de_program"][728] = 1
        report, _ = score.evaluate(cases, policies)
        self.assertFalse(report["overall_pass"])
        self.assertEqual(report["program_pass"], {"de": False, "es": True})
        for group in report["gates"]["de"].values():
            for comparison in group.values():
                self.assertFalse(comparison["point_pass"])

    def test_concentrated_gains_and_micro_weighting(self):
        cases, policies = fixture()
        # One long block gives large positive pooled differences, but many
        # resamples omit that block, so both lower bounds must be zero.
        for row in cases["de"]:
            row.update(x=[728] * 40, y=[0] * 40)
        for row in cases["de"][:12]:
            row.update(x=[11] * 400, y=[1] * 400)
        report, _ = score.evaluate(cases, policies)
        self.assertFalse(report["overall_pass"])
        for ref in ("base", "de_fixed"):
            c = report["gates"]["de"]["de"][ref]
            self.assertAlmostEqual(c["delta_pp"], 100 * 4800 / (4800 + 372 * 40))
            self.assertTrue(c["point_pass"])
            self.assertFalse(c["pass"])
            self.assertEqual(c["lower_pp"], 0)
            # Verify against direct sampling of block indices, preserving repeats.
            rng = np.random.Generator(np.random.PCG64(20261212))
            draws = rng.integers(0, 32, size=(2, 20_000, 32))[1]
            hits = np.sum(draws == 0, axis=1)
            pct = 100 * 400 * hits / (400 * hits + 40 * (32 - hits))
            self.assertAlmostEqual(c["upper_pp"], np.quantile(pct, 0.9875))

    def test_reject_invalid_data(self):
        cases, policies = fixture()
        row = cases["en"][0]
        for key, bad in (("id", "x" * 64), ("id", cases["en"][1]["id"]),
                         ("x", [729] * 400), ("x", [-1] * 400), ("x", [2] * 399),
                         ("y", [27] * 400), ("y", [False] * 400), ("y", [0.0] * 400)):
            good = row[key]
            row[key] = bad
            with self.assertRaises(ValueError):
                score.validate(cases, policies)
            row[key] = good
        with self.assertRaises(ValueError):
            score.validate(cases, dict(policies, base=[0] * 728))
        with self.assertRaises(ValueError):
            score.validate(cases, dict(policies, es_program=[True] * 729))
        with self.assertRaises(ValueError):
            score.validate(cases, dict(policies, extra=[]))
        with self.assertRaises(ValueError):
            score.validate(dict(cases, en=cases["en"][1:]), policies)
        with self.assertRaises(ValueError):
            json.loads('{"base":1, "base":2}', object_pairs_hook=score.unique_keys)


if __name__ == "__main__":
    unittest.main()
