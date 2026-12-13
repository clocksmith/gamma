import unittest,math
import torch as t
from objective import index,evaluate,check_grad
ROWS=[dict(pair=k,gold=v) for k,v in [(7,'NO'),(2,'YES'),(7,'YES'),(2,'NO')]]
I=index(ROWS)

def loss(arm,vals):
    x=t.tensor(vals,dtype=t.double,requires_grad=True)
    l,b=evaluate(arm,x,I)
    l.backward()
    check_grad(arm,x.grad,I)
    return float(l.detach()),x.grad,b

class Test(unittest.TestCase):
    def test_finite_difference(self):
        ms=[4.,-2.,1.,-1.5]
        for arm in ('profile','paired'):
            _,grad,_=loss(arm,ms)
            for k,g in enumerate(grad):
                h=.00001
                def fx(tau):return loss(arm,[v+(tau if j==k else 0.) for j,v in enumerate(ms)])[0]
                self.assertAlmostEqual(float(g),(fx(h)-fx(-h))/(2*h),places=8)
    def test_shared_translation(self):
        for a in ('profile','paired'):
            r,g,b=loss(a,[2.,-4.,7.,9.])
            x,h,c=loss(a,[9.,3.,14.,16.])
            self.assertAlmostEqual(r,x)
            self.assertTrue(t.allclose(g,h,rtol=0.,atol=1e-12))
            if a=='profile': self.assertAlmostEqual(b-c,7.)
    def test_pair_translation(self):
        x=[4.,-3.,5.,-4.]
        y=[0.,.5,1.,-.5]
        self.assertEqual(loss('paired',x)[0],loss('paired',y)[0])
        self.assertGreater(loss('profile',x)[0],loss('profile',y)[0])
    def test_ambiguous(self):
        for a in ('paired','profile'):
            v,g,b=loss(a,[6.,6.,6.,6.])
            self.assertAlmostEqual(v,math.log(2))
            self.assertEqual(g.tolist(),[.125,-.125,-.125,.125])
    def test_saturated(self):
        for a in ('paired','profile'):
            r,g,b=loss(a,[-80.,-60.,80.,92.])
            self.assertTrue(math.isfinite(r+b))
            self.assertGreater(r,20)
    def test_bounds(self):
        for x in [ROWS[1:],[],ROWS+ROWS]:
            with self.assertRaises(ValueError):index(x)
        with self.assertRaises(ValueError):loss('raw',[1.]*4)
        with self.assertRaises(ValueError):loss('profile',[float('inf')]*4)
        with self.assertRaises(ArithmeticError):check_grad('paired',t.tensor([.5,.5,-.4,-.6]),I)
        with self.assertRaises(ArithmeticError):check_grad('profile',t.tensor([.5,.5,-.4,-.4]),I)
if __name__=='__main__':unittest.main()
