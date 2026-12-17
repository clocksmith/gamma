"""Construct a small artificial scorecard to test deidentification and refusal paths."""
from copy import deepcopy
import unittest

from gates import ARMS, FORKS, evaluate, gates
from inputs import key
from publish import make_row
from replay import matched, recount
from test_gates import events
from independent import read as standalone


def synthetic():
    signals=list(events())
    rows=[]
    for i in range(64):
        x,y=signals[2*i:2*i+2]
        # The token-shaped stand-ins must vanish in the public output.
        x.update(baseMs=3, bytes=4, liveDigest="private", ids=[123456])
        branches=[dict(role=j,logp=-j-3,ids=[654321]) for j in range(38)]
        F=dict(case=str(i),branches=branches,baseRole=0,ms=90,after="hash")
        y.update(bytes=7,branches=(branches if i<=32 else [])+[dict(role=38,logp=-2)],baseRole=38)
        def fake(n,base):
            ok=[int(j==base) for j in range(n)]
            return dict(action=1,base_role=base,gold_top2=1,gold_full=1,
                        direct=dict(branches=ok),corrected=dict(branches=ok))
        rows.append(make_row(x,F,y,fake(38,0),fake(39,38)))
    for r in rows:
        r["first"]["n"]=33
    picks=gates(signals)["plans"]
    graded={k:{r["id"]:matched(r,k) for r in rows} for k in FORKS}
    result=evaluate(picks,graded)
    return dict(device=[dict(start=0,end=64,first=64*38,second=64+33*38)],rows=rows,
                selection_digest=key(picks),decision_digest=key(result))


class Recount(unittest.TestCase):
    def test_minimal(self):
        record=synthetic()
        self.assertNotIn("private",str(record))
        self.assertNotIn("654321]",str(record))
        report,coverage,_,_=recount(record)
        self.assertEqual(report["base"]["direct"],64)
        self.assertFalse(report["proceed"])
        self.assertEqual(coverage["second"]["opportunities"],33)

    def test_second_calculation(self):
        record=synthetic()
        self.assertEqual(standalone(record),recount(record)[0])
        for i,row in enumerate(record["rows"]):
            if i%3==0:
                row["first"]["direct"]=[i%10+1]
                row["second"]["direct"]=[]
                row["first"]["corrected"]=[1,2]
                row["second"]["corrected"]=[0] if i<=32 else []
        marks={f:{r["id"]:matched(r,f) for r in record["rows"]} for f in FORKS}
        decision=evaluate(gates(events())["plans"],marks)
        record["decision_digest"]=key(decision)
        self.assertTrue(decision["proceed"])
        self.assertEqual(standalone(record),decision)
        self.assertEqual(recount(record)[0],decision)
        record["decision_digest"]="0"*64
        with self.assertRaises(ValueError):
            standalone(record)

    def test_corruption(self):
        for change in (lambda r: r.pop(),lambda r:r[0]["first"].update(base=1),
                       lambda r:r[0]["first"].update(mass=0),
                       lambda r:r[0]["second"].update(direct=[44]),
                       lambda r:r[0].update(id=r[1]["id"])):
            record=synthetic()
            change(record["rows"])
            with self.assertRaises((ValueError,AssertionError)):
                recount(record)


if __name__=="__main__":
    unittest.main()
