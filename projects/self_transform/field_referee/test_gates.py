import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gates import evaluate, gates, main, ranks


def events():
    for i in range(64):
        for kind in ("base", "optional"):
            yield dict(event=kind,index=i,case=str(i),
                       signals=dict(n=1 if kind=="optional" and i>32 else 2,
                                    maxErr=.001,margin=i+1,mass=0.4,js=i/100))


def graded():
    def outcome(i):
        return dict(base=int(i>=32),full=dict(rescue=int(i<6),spoil=int(i>=32)),
                    top2=dict(rescue=int(i<2)))
    return {fork:{str(i):{m:outcome(i) for m in ("direct","corrected")} for i in range(64)}
            for fork in ("first","second")}


class GateTests(unittest.TestCase):
    def test_midrank(self):
        self.assertEqual(ranks([(2,2),(5,0),(4,2),(3,1)]),{2:.75,5:.125,4:.75,3:.375})

    def test_eligibility(self):
        budget=gates(events())
        self.assertTrue(budget["loop_usable"])
        self.assertEqual(len(budget["plans"]),14)
        for picks in budget["plans"].values():
            self.assertEqual(len(picks),16)
            self.assertEqual(len({i for i,_ in picks}),16)
        self.assertNotEqual(budget["plans"]["first-margin"],budget["plans"]["first-loop"])
        bad=list(events())
        bad[0]["signals"]["maxErr"]=.101
        self.assertFalse(any(name.endswith(("loop","combined")) for name in gates(bad)["plans"]))

    def test_gate_excludes_random_and_counts_union_once(self):
        p=[[str(i),"first"] for i in range(16)]
        self.assertFalse(evaluate({"first-random":p},graded())["proceed"])
        r=evaluate({"first-margin":p},graded())
        self.assertEqual(r["available"]["direct"]["either"],6)
        self.assertEqual(r["available"]["direct"]["perfect_at_budget"],38)
        self.assertEqual(r["gated"]["first-margin"]["direct"]["top2"],2)
        self.assertTrue(r["proceed"])
        with self.assertRaises(AssertionError):
            evaluate({"bad":p+p},graded())

    def test_labels_cannot_change_selections(self):
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/"events"
            out=Path(tmp)/"plan"
            file.write_text("".join(json.dumps(r)+"\n" for r in events()))
            main(file,out)
            changed=list(events())
            for x in changed:
                x["answer"]=1
            self.assertEqual(gates(changed),gates(events()))
            with self.assertRaises(FileExistsError):
                main(file,out)


if __name__=="__main__":
    unittest.main()
