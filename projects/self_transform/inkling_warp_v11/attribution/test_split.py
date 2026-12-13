import math,unittest
from split import decompose,reduction,validate

class Test(unittest.TestCase):
    def test_common(self):
        a=decompose([(4.,4.),(4.,4.)])
        b=decompose([(0.,0.),(0.,0.)])
        self.assertAlmostEqual(a['offset'],-4.)
        self.assertAlmostEqual(a['centers'],0.)
        self.assertAlmostEqual(a['gap'],math.log(2))
        self.assertAlmostEqual(reduction([a],[b])['share'],1.)
        self.assertTrue(reduction([a],[b])['majority'])
        self.assertFalse(reduction([b],[a])['majority'])
    def test_spread(self):
        a=decompose([(4.,4.),(-4.,-4.)])
        b=decompose([(0.,0.)])
        self.assertAlmostEqual(a['offset'],0.)
        self.assertAlmostEqual(a['shared'],0.)
        self.assertGreater(a['centers'],1.)
        self.assertFalse(reduction([a],[b])['majority'])
    def test_gap(self):
        a=decompose([(0.,0.)])
        b=decompose([(2.,-2.)])
        self.assertAlmostEqual(b['shared']+b['centers'],0.)
        self.assertGreater(a['gap'],b['gap'])
        self.assertAlmostEqual(reduction([a],[b])['share'],0.)
    def test_common_shift(self):
        g=[(-2.,3.),(3.,1.),(100.,-50.),(3.,-6.)]
        a=decompose(g)
        b=decompose([(p+12,n+12) for p,n in g])
        self.assertAlmostEqual(a['offset'],b['offset']+12)
        for f in ['gap','centers']:self.assertAlmostEqual(a[f],b[f])
    def test_simple_reversal(self):
        a=decompose([(2.,3.),(0.,4.)])
        b=decompose([(3.,2.),(4.,0.)])
        self.assertAlmostEqual(a['offset'],b['offset'])
        self.assertGreater(a['gap'],b['gap'])
    def test_bad(self):
        for x in [[],[(0.,float('nan'))],[(float('inf'),1.)]]:
            with self.assertRaises(ValueError):decompose(x)
if __name__=='__main__':unittest.main()
