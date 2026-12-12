"""Synthetic controls only. Run python3 -m unittest judge.test_score from the parent."""
import json
import unittest

import numpy as np

from .score import evaluate


class Controls(unittest.TestCase):
    def setUp(self):
        self.y = np.tile([1, 2, 3, 1], 50)
        self.y[100:] += 3
        self.s = np.tile([11, 12, 13, 14], 50)
        base = self.y.copy()
        for i in (0, 100):
            base[i:i+5] = self.y[i:i+5] % 6 + 1
        self.p = {"base": base}
        for task, i in (("motion", 0), ("posture", 100)):
            self.p[task + "_fixed"] = base.copy()
            for arm, n in (("adapter", 4), ("program", 3)):
                p = self.p[task + "_" + arm] = base.copy()
                p[i:i+n] = self.y[i:i+n]
                p[100-i+8] = self.y[i+8]  # one other-skill regression
                if arm == "program":
                    p[i+7] = self.y[100-i+7]  # net +2, three positive subjects
                    p[i+4] = self.y[100-i+4]  # wrong to wrong

    def score(self):
        return evaluate(self.y, self.s, self.p)

    def test_boundaries_and_counts(self):
        r = self.score()
        json.dumps(r, allow_nan=False)
        self.assertTrue(r["adapter_pass"] and r["program_pass"])
        t = r["tasks"]["motion"]
        self.assertEqual(t["base"]["errors"], 5)
        a = t["arms"]["program"]
        self.assertEqual((a["share"], a["cross_skill_loss_pp"]), (0.5, 1))
        m = a["target"]
        self.assertEqual((m["corrected"], m["broken"], m["net"]), (3, 1, 2))
        self.assertEqual((m["accuracy"], m["gain_pp"]), (0.97, 2))
        self.assertEqual(m["by_subject"]["14"]["net"], -1)
        self.assertIn([1, 2, 4, 1], m["changed_confusions"])
        self.assertEqual(t["arms"]["fixed"]["target"]["changed_confusions"], [])

    def test_adapter_threshold_and_dependency(self):
        p = self.p["posture_adapter"]
        p[103] = self.p["base"][103]
        self.assertTrue(self.score()["adapter_pass"])
        p[107] = 1
        r = self.score()
        self.assertFalse(r["adapter_pass"] or r["program_pass"])

    def test_program_share_and_gain(self):
        self.p["motion_adapter"][4] = self.y[4]
        r = self.score()
        self.assertTrue(r["adapter_pass"])
        self.assertFalse(r["program_pass"])
        self.p["motion_adapter"][3:5] = self.p["base"][3:5]
        self.assertTrue(self.score()["program_pass"])
        self.p["motion_program"][11] = 6
        self.assertFalse(self.score()["program_pass"])

    def test_subject_tie(self):
        p = self.p["motion_program"]
        p[2] = self.p["base"][2]
        p[4] = self.y[4]
        r = self.score()
        self.assertEqual(r["tasks"]["motion"]["arms"]["program"]["target"]["net"], 2)
        self.assertFalse(r["program_pass"])

    def test_cross_loss(self):
        for arm in ("program", "adapter"):
            self.p["posture_" + arm][9] = 6
            r = self.score()
            self.assertFalse(r["program_pass"])
            self.assertEqual(r["adapter_pass"], arm == "program")

    def test_base_requirements(self):
        self.p["base"][4] = self.y[4]
        self.assertFalse(self.score()["adapter_pass"])
        self.p["base"][:100] = self.y[:100]
        self.p["base"][[0, 1, 4, 5, 8]] = 6
        t = self.score()["tasks"]["motion"]
        self.assertFalse(t["headroom"])
        self.assertEqual(t["base"]["subjects_with_errors"], 2)

    def test_reject_invalid_inputs(self):
        with self.assertRaises(ValueError):
            evaluate(self.y, self.s, dict(self.p, extra=self.y))
        with self.assertRaises(ValueError):
            evaluate(self.y, self.s[:-1], self.p)
        self.p["motion_fixed"][0] = 0
        with self.assertRaises(ValueError):
            self.score()
