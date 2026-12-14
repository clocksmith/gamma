"""Gradient, conditional minima, metric and exact discrete-descent tests."""
import unittest
import numpy as np
import train_turns as tt


class TestFit(unittest.TestCase):
    def test_finite(self):
        rng=np.random.default_rng(203)
        n,d=4,16
        h=rng.normal(size=(n*6,d))
        label=np.arange(len(h))%n
        fit=tt.problem(h,label,n,.3)
        x,y,ideal,H,U,pen=fit
        np.testing.assert_allclose(U.T@U,np.linalg.inv(H),atol=1e-13)
        np.testing.assert_allclose(ideal@H,y.T@h,atol=1e-12)
        obj=lambda w:tt.objective(w,x,y,pen)
        for b in (2,8):
            p=rng.normal(size=(n,d//b,1<<b,b))
            z=tt.feedback(p,ideal,U)
            w=tt.assemble(p,z)
            direction=rng.normal(size=w.shape)
            eps=1e-5
            deriv=(obj(w+eps*direction)-obj(w-eps*direction))/(2*eps)
            analytic=2*np.sum(((x@w.T-y).T@x+pen*w)*direction)
            self.assertAlmostEqual(deriv,analytic,places=6)
            for reverse in (True,False):
                before=obj(w)
                # Independently solve each conditional problem by full replacement.
                z2=z.copy()
                for g in (reversed(range(d//b)) if reverse else range(d//b)):
                    for i in range(n):
                        cand=np.broadcast_to(w[i],(1<<b,d)).copy()
                        cand[:,g*b:(g+1)*b]=p[i,g]
                        costs=np.square(cand@x.T-y[:,i]).sum(axis=1)+pen*np.square(cand).sum(axis=1)
                        z2[i,g]=costs.argmin()
                        w[i]=cand[z2[i,g]]
                report=tt.backtrain(p,z,fit,reverse)
                np.testing.assert_equal(z,z2)
                v=tt.assemble(p,z)
                self.assertLessEqual(obj(v),before+1e-9)
                self.assertAlmostEqual(before-obj(v),report['predicted_drop'],places=8)
                self.assertGreaterEqual(obj(v),obj(ideal))


if __name__=='__main__':
    unittest.main()
