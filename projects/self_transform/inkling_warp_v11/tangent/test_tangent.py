import unittest
import numpy as np
import torch as t
from finite import field,certificate,jacobian
from minor_check import audit,scalar,determinant
from effects import jac,profile,diagnostics,nonlinear

class Linear(unittest.TestCase):
    def test_range(self):
        f=np.finfo(np.float32)
        nums=np.array([0,1,-1,f.smallest_subnormal,-f.tiny,f.max],'<f4')
        self.assertEqual(field(nums).tolist(),[scalar(v) for v in nums])
        with self.assertRaises(AssertionError):field(np.array([np.inf],'<f4'))
        self.assertEqual(determinant([[1,2],[3,4]]),65519)

    def test_minor(self):
        rng=np.random.default_rng(42)
        x=rng.normal(size=(10,7,17)).astype('f4')
        g=rng.normal(size=(10,7,11)).astype('f4')
        u=rng.integers(-64,65,11,dtype='i2')
        p=rng.integers(2**16,2**30,11)
        a=certificate(x,g,u,p)
        self.assertEqual(audit(a,10,17),10)
        a['determinant']+=1
        with self.assertRaises(ValueError):audit(a,10,17)
        x[4]=x[3]
        g[4]=g[3]
        x[:,:,0]=0.
        b=certificate(x,g,u,p)
        self.assertEqual(audit(b,10,17),9)
        self.assertNotIn(0,b['cols'])
        self.assertTrue(all(j>0 for j in b['cols']))

    def test_interpolation(self):
        rng=t.Generator().manual_seed(113)
        def draws(*s):return t.randn(*s,generator=rng,dtype=t.float64)
        k,g,u=draws(13,7,24),draws(13,7,19),draws(19)
        h=jac(k,g,u)
        status,pinv=profile(h)
        self.assertEqual(status['rank'],13)
        random_D=draws(19,24)
        resp=k@random_D.T
        v,r=diagnostics(k,g,u,h,pinv,resp)
        self.assertLess(r['relative_error'],1e-12)
        self.assertGreater(r['best_four'],.1)
        f=nonlinear(t.ones(13),t.ones(13),t.zeros(13),r['linear'])
        self.assertEqual(f['disagreed'],13)
        first=draws(24)
        _,s=diagnostics(k,g,u,h,pinv,k@t.outer(u,first).T)
        self.assertLess(s['best_one'],1e-12)
        self.assertLessEqual(s['norm_ratio'],float(first.norm())/24**.5)

if __name__=='__main__':unittest.main()
