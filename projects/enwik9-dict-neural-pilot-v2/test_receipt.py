"""Reconcile the saved S0 record without fitting or reading the corpus."""
import hashlib
import json
import math
import unittest
from fractions import Fraction

from screen import HERE, audit


class Receipt(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "screen.json").read_bytes())
        self.rows = self.data["rows"]

    def test_history_and_decision(self):
        result = audit(self.data)
        self.assertEqual(len(self.rows), 22)
        ordinary, adjusted = [], []
        for r in self.rows:
            arm = r["config"][0]
            fixed = sum(a["bytes"] for a in r["assets"].values()) + 128
            payload = math.ceil(r["bits"]/8) if "bits" in r else r["payload"]
            h = Fraction(1)
            if r["history"]:
                a,b,c = [r["history"][k]["bytes"] for k in ("both","left","right")]
                h = min(h, Fraction(a-b,c))
                for stream in r["history"].values():
                    self.assertEqual(len(bytes.fromhex(stream["sha256"])), 32)
            self.assertEqual(Fraction(*r["factor"]), h)
            total = 7*payload + fixed
            hist = 7*math.ceil(payload*h) + fixed
            self.assertEqual((r["projected"],r["adjusted"]), (total,hist))
            if arm == "mapped":
                candidate = total
            else:
                ordinary.append(total)
                adjusted.append(hist)
        bar = 99*min(ordinary)//100
        self.assertEqual(result["projected"]["ceiling"], bar)
        self.assertEqual(result["adjusted"]["ceiling"], 99*min(adjusted)//100)
        self.assertEqual(result["bufferedCeiling"], 102*bar//100)
        self.assertEqual(candidate-102*bar//100, 648570)
        self.assertEqual(result["outcome"], "MISS")

    def test_neural_work(self):
        neural = {r["config"][0]:r for r in self.rows if "bits" in r}
        for arm, (d,v) in {"C6":(128,256),"C7":(128,1024),"mapped":(192,321)}.items():
            r = neural[arm]
            h = r["shape"]["hidden"]
            n = r["trainTargets"]
            macs = n*(h*(d+16)+16*v)
            self.assertTrue(69300000000 <= macs <= 70000000000)
            self.assertGreater(macs + n*(d+16), 70000000000)
            self.assertEqual(r["shape"]["trainingMACs"], 12*macs)
            self.assertEqual([x["updates"] for x in r["epochs"]], [3907,7814,11721,15628])
        for part in ("train","tune"):
            counts = neural["mapped"][part+"Counts"]
            self.assertEqual(counts["tokens"], neural["C7"][part+"Targets"])
            self.assertLessEqual(counts["ambiguousEnds"], counts["tokens"])
        self.assertTrue(0 < neural["mapped"]["endBits"] < neural["mapped"]["bits"])

    def test_integrity(self):
        self.assertEqual(hashlib.sha256((HERE/"screen.json").read_bytes()).hexdigest(),
                         "212b3b2044a764ebecc821de12ca2d5bb091d3ccd18b5966ff86cbd8d7b3fa98")
        self.data["decision"]["outcome"] = "REQUIRE_S1"
        with self.assertRaisesRegex(ValueError,"selection"):
            audit(self.data)
