from fractions import Fraction as F
from pathlib import Path
import copy,unittest
from domain_check import score,read,decode,domain_map,votes,holm

class TestDomain(unittest.TestCase):
    def test_ties(self):
        self.assertEqual(votes([0]*10,True),((0,10,0),F(1)))
        self.assertEqual(votes([3]*10,True),((10,0,0),F(1,1024)))
        self.assertEqual(votes([3]*8+[0,-5],True),((8,1,1),F(10,512)))
    def test_family(self):
        r=holm(dict(no=F(1,1),ok=F(1,8),same=F(1,8),half=F(1,2)))
        self.assertEqual([r[k] for k in ('no','ok','same','half')],[1,F(1,2),F(1,2),1])
    def test_assignment(self):
        actual=read('mapping.json')
        mapping=domain_map(actual)
        a,b=list(mapping)[:2]
        mapping[a][0],mapping[b][0]=mapping[b][0],mapping[a][0]
        with self.assertRaisesRegex(ValueError,'membership'):domain_map(actual)
        mapping.pop(a)
        with self.assertRaisesRegex(ValueError,'missing domain'):domain_map(actual)
        with self.assertRaisesRegex(ValueError,'duplicate key'):decode('{"a":0,"a":1}')
    def test_input(self):
        panel=read('../bithead/panel.json')
        ref=read('../route/verdict.json')
        rows=[decode(row)for folder in ('bithead','route')
              for row in Path('..',folder,'runs','predictions.jsonl').read_bytes().splitlines()]
        for x in [rows[:-1],rows+rows[:1]]:
            with self.assertRaises(ValueError):score(x,panel,ref)
        bad=copy.deepcopy(rows)
        bad[2]['indices'][:2]=bad[2]['indices'][:2][::-1]
        with self.assertRaisesRegex(ValueError,'row order'):score(bad,panel,ref)
        rows[3]['predicted'][4]=-1
        with self.assertRaisesRegex(ValueError,'predicted'):score(rows,panel,ref)
if __name__=='__main__':unittest.main()
