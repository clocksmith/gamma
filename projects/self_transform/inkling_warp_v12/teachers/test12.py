"""Dry-run test before receipt generation. Uses no model weights."""
from pathlib import Path
import json, tempfile, unittest
import judge12 as j
import corpus as c


class Test(unittest.TestCase):
    def test_repair(self):
        self.assertEqual(j.choices([[1,1,32]],[32,33],33),dict(correct=False,free=False,margin=0))
        self.assertTrue(j.choices([[1,1,145914]],[146946,145914],145914)['correct'])
        with self.assertRaises(ValueError):j.choices([[1,0,33]],[32,33],32)

    def test_code(self):
        v=[[1,3,2,-4,False,False],[1,2,1,0,True,False],
           [1,1.5,1,1,True,True]]
        self.assertEqual(j.score_code(v)['nll'],1.5)
        self.assertEqual(j.score_code(v)['token'],.5)
        with self.assertRaises(ValueError):j.score_code(v[:-1])

    def test_gate(self):
        def make(nloss,good):
            return dict(keep={i:dict(correct=i>=nloss,free=True) for i in range(16)},
                        code={i:dict(nll=1.-.1*(i<good),token=.5+.02*(i<good),entire=False,
                                     first=True,premature=0,stop=True,stop_p=.2,length=3) for i in range(24)},
                        repair={i:dict(both=i<good//4,items=1+int(i<good//4),
                                       margin=float(i<good),free=0,free_both=False) for i in range(20)},
                        input='pin',model_s=1.,head_s=1.,peak_kib=8)
        b=make(0,0)
        for lost,n,code,repair in [(1,17,True,True),(2,17,False,False),(1,16,False,True),(0,15,False,False)]:
            r=j.grade(make(lost,n),b)
            self.assertEqual((r['qualifies_code'],r['qualifies_repair']),(code,repair))

    def test_layout(self):
        p=c.paths(dict(solutions=[('sample',[100,200,300],[12,13])],
                       repairs=[('r',[5,6],[3,4])]))
        self.assertEqual(p[0][3:],([2,3,4],[12,13,c.STOP]))
        self.assertEqual([len(x) for x in c.pack(p,7)],[2,1])
        self.assertEqual(p[1][4]+p[2][4],[32,33])

    def test_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'d'
            f.write_text('{"a":0,"a":1}')
            with self.assertRaises(ValueError):j.read(f)


if __name__=='__main__':unittest.main()
