"""Synthetic fixtures only. Run python -m unittest -v."""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import score


def fixture(mode="dev"):
    cases, preds = [], []
    for skill in ("range", "binding", "retain"):
        primary = skill != "retain"
        size = (12 if mode == "dev" else 32) if primary else 16
        for i in range(-4 if primary else 0, size):
            cid = f"{skill}{i}"
            cases.append(dict(id=cid, skill=skill, split="support" if i < 0 else "test",
                              prompt=cid, answer="Yes"))
            if i < 0:
                continue
            threshold = 4 if primary else 14
            preds.append(dict(id=cid, arm="base", output="Yes" if i < threshold else ""))
            for s in ("range", "binding"):
                for arm, gain in dict(icl=2, seed=0, coord=0, lora=2,
                                      anchor=1 if mode == "dev" else 8).items():
                    hit = i < threshold + (gain if s == skill else 0)
                    preds.append(dict(id=cid, arm=arm, specialist=s, output="Yes" if hit else ""))
    return cases, preds


def put(preds, cid, output, arm="anchor", specialist="range"):
    row, = [r for r in preds if r["id"] == cid and r["arm"] == arm
            and r.get("specialist") == specialist]
    row["output"] = output


class Scoring(unittest.TestCase):
    def test_dev_success(self):
        cases, preds = fixture()
        out = score.score("dev", cases[::-1], preds[::-1])
        self.assertTrue(out["passed"])
        self.assertEqual(out["prediction_count"], 440)
        self.assertEqual(out["specialists"]["binding"]["anchor"]["binding"]["fixes"], 1)

    def test_dev_minimums(self):
        for arm in ("icl", "lora", "anchor"):
            for skill in ("range", "binding"):
                cases, preds = fixture()
                put(preds, skill+"4", "no", arm, skill)
                self.assertFalse(score.score("dev", cases, preds)["passed"])
        cases, preds = fixture()
        put(preds, "retain0", "no", "base", None)
        self.assertFalse(score.score("dev", cases, preds)["passed"])

    def test_dev_base_boundaries(self):
        for count in (1, 2, 9, 10):
            cases, preds = fixture()
            for i in range(12):
                put(preds, f"binding{i}", "Yes" if i < count else "", "base", None)
            out = score.score("dev", cases, preds)
            self.assertEqual(out["checks"]["binding.base_range"], count in (2, 9))

    def test_normalization(self):
        cases, preds = fixture()
        put(preds, "range4", " \nYes\t")
        put(preds, "retain0", " yES ")
        self.assertTrue(score.score("dev", cases, preds)["passed"])
        for value in ("yes", "Yes because", "Yes\nYes", ""):
            put(preds, "range4", value)
            self.assertFalse(score.score("dev", cases, preds)["passed"])

    def test_no_offsetting_breaks(self):
        for mode, skill, new in (("dev", "retain", 14), ("sealed", "retain", 14),
                                 ("sealed", "binding", 4)):
            cases, preds = fixture(mode)
            put(preds, skill+"0", "no")
            put(preds, skill+str(new), "Yes")
            out = score.score(mode, cases, preds)
            self.assertFalse(out["passed"])
            row = out["specialists"]["range"]["anchor"][skill]
            self.assertEqual((row["breaks"], row["fixes"], row["net"]), (1, 1, 0))

    def test_exact_statistics(self):
        self.assertEqual(score.sign_p(0, 0), 1)
        self.assertEqual(score.sign_p(3, 1), Fraction(5, 16))
        self.assertEqual(score.sign_p(1, 3), Fraction(15, 16))
        p = {i: Fraction(n, 1000) for i, n in enumerate([9, 5, 2, 4, 4, 26])}
        self.assertEqual(score.holm(p), {i: Fraction(n, 1000) for i, n in
                                         enumerate([20, 20, 12, 20, 20, 26])})

    def test_sealed_six_way_family(self):
        cases, preds = fixture("sealed")
        out = score.score("sealed", cases, preds)
        self.assertTrue(out["passed"])
        self.assertEqual(out["prediction_count"], 880)
        self.assertEqual(out["anchor_vs"]["range"]["base"]["p_holm"], 6/256)
        for skill in ("range", "binding"):
            put(preds, skill+"11", "", "anchor", skill)
        self.assertFalse(score.score("sealed", cases, preds)["passed"])

    def test_sealed_comparators(self):
        for arm in ("coord", "seed"):
            cases, preds = fixture("sealed")
            for i in range(4, 11):
                put(preds, f"binding{i}", "Yes", arm, "binding")
            out = score.score("sealed", cases, preds)
            self.assertFalse(out["passed"])
            self.assertEqual(out["anchor_vs"]["binding"][arm]["net"], 1)

    def test_sealed_lora(self):
        for gain in (1, 2, 16, 17):
            cases, preds = fixture("sealed")
            for i in range(4, 21):
                put(preds, f"range{i}", "Yes" if i < gain+4 else "", "lora")
            out = score.score("sealed", cases, preds)
            self.assertEqual(out["passed"], gain in (2, 16))

    def test_invalid_receipts(self):
        cases, preds = fixture()
        for bad in (preds[:-1], preds+[preds[0]], [preds[0]]+preds[:-1],
                    preds[1:], [None]+preds[1:]):
            with self.assertRaises(ValueError):
                score.score("dev", cases, bad)
        for idx, change in ((0, dict(specialist=None)), (1, dict(specialist="retain")),
                            (1, dict(arm="unknown")), (0, dict(output=1)),
                            (0, dict(id="range-1")), (1, dict(output=None)),
                            (1, dict(specialist=[])), (1, dict(output="\ud800"))):
            bad = preds.copy()
            bad[idx] = dict(bad[idx], **change)
            with self.assertRaises(ValueError):
                score.score("dev", cases, bad)
        for bad in (cases[1:], cases+[cases[0]], [dict(cases[0], skill="retain")]+cases[1:],
                    [dict(cases[0], answer="  ")]+cases[1:]):
            with self.assertRaises(ValueError):
                score.score("dev", bad, preds)
        with self.assertRaises(ValueError):
            score.score("sealed", cases, preds)

    def test_cli(self):
        cases, preds = fixture()
        with tempfile.TemporaryDirectory(dir=".") as d:
            cp, pp = Path(d)/"cases.json", Path(d)/"predictions.json"
            cp.write_text(json.dumps(cases))
            def run(data, expected):
                pp.write_bytes(data)
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    rc = score.main(["dev", str(cp), str(pp)])
                result = json.loads(output.getvalue())
                self.assertEqual(rc, expected)
                self.assertEqual(result["passed"], expected == 0)
                self.assertEqual(result["valid"], expected != 2)
                if expected != 2:
                    self.assertEqual(result["predictions_sha256"], hashlib.sha256(data).hexdigest())
            run(json.dumps(preds).encode(), 0)
            put(preds, "range4", "")
            run(json.dumps(preds).encode(), 1)
            for data in (b'{}', b'[{"arm":"a","arm":"b"}]', b'[NaN]', b'[1e900]',
                         b'[', b'\xff', b'[]'):
                run(data, 2)


if __name__ == "__main__":
    unittest.main()
