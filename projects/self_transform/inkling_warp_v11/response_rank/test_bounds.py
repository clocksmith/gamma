"""Model-free tests. Check exact products, proof directions, and projections under perturbation."""
from fractions import Fraction as F
import unittest,copy
import numpy as np
from summary_exact import Summary,units,integral,exact_product
from propose import certified,float_block,rationalize,analyze
from proof_int import witness,enlarge

def integer(x):
    return np.array(x,dtype='int64').astype(object)

class Check(unittest.TestCase):
    def test_digits(self):
        rng=np.random.default_rng(29775)
        a,b=(rng.normal(size=(8,3072)).astype('f') for _ in range(2))
        a[1,3]=np.nextafter(np.float32(0.),np.float32(1.))
        b[0,8]=np.finfo('f').max
        x,s=units(a)
        y,k=units(b)
        u,v=integral(x),integral(y)
        self.assertTrue(np.array_equal(exact_product(x,y),u@v.T))
        self.assertTrue(np.array_equal(exact_product(x,np.zeros_like(y)),np.zeros((8,8))))
        self.assertEqual(u[1,3]/(1<<s),a[1,3])
        self.assertEqual(v[0,8]/(1<<k),b[0,8])

    def test_full(self):
        rng=np.random.default_rng(412)
        a,b,x=(rng.normal(size=shape).astype('f') for shape in ((5,11),(9,5),(4,11)))
        s=np.array([[2.**-j] for j in range(9)])
        c=Summary(a,b,2,x,s)
        q=rng.integers(-300,200,(9,11))
        ew,ex=c.measure([q[:4],q[4:]])
        def arr(m):return np.frompyfunc(lambda z:F(float(z)),1,1)(m)
        d=q*arr(s)-2*arr(b)@arr(a)
        self.assertEqual(F(ew,1<<(2*c.k)),(d*d).sum())
        self.assertEqual(F(ex,1<<(2*c.l)),((d@arr(x).T)**2).sum())
        with self.assertRaises(ValueError):c.measure([q[:-1]])
        v=c.report()
        v['methods']={'m':dict(exact=[ew,ex])}
        report=analyze([v],'m')
        self.assertEqual(report['real']['upper'],0)

    def test_joint_obstruction(self):
        g=integer(np.eye(2))
        w=integer(np.diag([1,5]))
        r=integer(np.diag([5,1]))
        c=certified([(g,w,r)],(2,2))
        self.assertEqual(c['one_axis'],dict(weight=1,response=1))
        self.assertEqual((c['lower'],c['upper']),(2,2))
        # At threshold 3 the tied plane needs a mixed direction.
        z=certified([(g,w,r)],(3,3))
        self.assertLessEqual(z['lower'],1)
        self.assertGreaterEqual(z['upper'],1)
        self.assertEqual(enlarge(25,36),64)
        self.assertEqual(enlarge(9,0),9)

    def test_allocation_and_ties(self):
        g=integer(np.eye(3))
        w=integer(np.diag([9,6,0]))
        u=integer(np.diag([3,1,0]))
        c=certified([(g,w,w),(g,u,u)],(5,5))
        self.assertEqual((c['lower'],c['upper']),(2,2))
        self.assertEqual(c['allocation'],[2,0])
        # Rank-deficient left source. The zero component cannot impose a rank.
        z=integer(np.diag([1,0,0]))
        c=certified([(z,w,w)],(2,2))
        self.assertEqual((c['lower'],c['upper']),(1,1))

    def test_approximation_is_not_evidence(self):
        g=integer(np.eye(4))
        w=integer(np.diag([12,10,8,6]))
        blk=(g,w,w)
        r=certified([blk],(7,7))
        self.assertEqual((r['lower'],r['upper']),(3,3))
        candidate=rationalize(float_block(blk,(7,7)),F(1,2))
        basis,den,vals,n=candidate
        for scale in (0,2,97):
            bad=(basis*scale,den,vals,n)
            z=witness([blk],(7,7),F(1,2),[bad])
            self.assertLessEqual(z['lower'],3)
            self.assertGreaterEqual(z['feasible']['rank'] if z['feasible'] else 4,3)
        with self.assertRaises(ValueError):
            witness([blk],(7,7),F(1,2),[(basis,den,[-1]*4,n)])
    def test_random_oracle(self):
        # With identical metrics the exact answer is an ordinary spectral tail.
        rng=np.random.default_rng(193)
        for m in range(2,11):
            b=rng.integers(-10,11,(m+3,m))
            a=rng.integers(-10,11,(m,m+1))
            g=integer(b.T@b)
            w=integer(a@a.T)
            sig=np.linalg.svd((b@a).astype(float),compute_uv=False)
            tail=np.cumsum((sig[::-1]**2))[::-1]
            target=int(tail[0]*.25)+1
            expected=int((tail>target).sum())
            out=certified([(g,w,w)],(target,target))
            self.assertEqual((out['lower'],out['upper']),(expected,expected))
if __name__=='__main__':unittest.main()
