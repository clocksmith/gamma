"""Synthetic consistency checks for the raw first-error decomposition."""
from copy import deepcopy
import unittest

from diagnose import mismatch, summarize


class Diagnosis(unittest.TestCase):
    def test_errors(self):
        ref=("call",[["a","x"],["b","y"]])
        self.assertEqual(mismatch(ref,ref),"exact")
        self.assertEqual(mismatch(("other",ref[1]),ref),"action")
        for i,pos in enumerate(("first","second")):
            for pair,label in [(["c","z"],"both"),(["c",ref[1][i][1]],"name"),
                               ([ref[1][i][0],"z"],"value")]:
                alt=deepcopy(ref)
                alt[1][i]=pair
                self.assertEqual(mismatch(alt,ref),pos+"-"+label)
        self.assertEqual(mismatch(("call",ref[1][:1]),ref),"second-missing")
        self.assertEqual(mismatch(ref,("call",ref[1][:1])),"second-extra")
        self.assertEqual(mismatch(("call",ref[1]+[["d","i"]]),ref),"later-extra")

    def test_impossible(self):
        fork=dict(direct=[],base=0,corrected=[],gold_full=1,gold_top2=0)
        a=dict(first={**fork,"direct":[1]},second=fork,action=1,panel_ms=1000,
               mismatch="first-both")
        data={"rows":[deepcopy(a) for i in range(64)]}
        data["rows"][0].update(mismatch="second-extra",first=fork,
                               second={**fork,"direct":[38],"gold_top2":1})
        report=summarize(data)
        self.assertEqual(report["by_changed_decision"]["second"]["close_call"],1)
        self.assertEqual(report["by_changed_decision"]["first"]["full_rescues"],63)
        for kind in ["second-value","later-extra","first-name","action","exact"]:
            data["rows"][0]["mismatch"]=kind
            with self.assertRaises(ValueError):
                summarize(data)


if __name__=="__main__":
    unittest.main()
