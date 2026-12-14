import unittest
import numpy as np
from turn_guard import corrections,rotate_verify

class Rotations(unittest.TestCase):
    def test_saturated_and_full(self):
        # Two protected and four active directions.
        x=np.eye(10)[:4]
        h=x+.5*np.eye(10)[4:8]
        a=x[:2]
        arms,stats=corrections(a,x,h)
        self.assertAlmostEqual(stats['kept'],1/5**.5)
        np.testing.assert_allclose(arms['turn']@arms['turn'].T,np.eye(2),atol=1e-12)
        np.testing.assert_allclose(arms['short'],arms['near'],atol=1e-12)
        a=np.eye(10)[8:]+.01*x[:2]
        f,stats=corrections(a,x,h)
        self.assertEqual(stats['kept'],1.)
        np.testing.assert_allclose(f['scaled'],f['turn'])
        self.assertLess(stats['turns']['forward'],1e-12)

    def test_fit_and_nearest(self):
        gen=np.random.default_rng(3422)
        a=gen.normal(size=(4,80));x=gen.normal(size=(40,80));h=gen.normal(size=(12,80))
        choices,stats=corrections(a,np.vstack((x,x[:2])),np.vstack((h,h[-1:])))
        self.assertEqual(stats['rank'],52)
        for v in choices.values():
            np.testing.assert_allclose(v@h.T,0,atol=1e-9)
        for k in ('short','scaled','near'):
            np.testing.assert_allclose(choices[k]@x.T,a@x.T,atol=1e-9)
            self.assertLessEqual(np.linalg.norm(choices['near']-a),np.linalg.norm(choices[k]-a)+1e-9)
            self.assertLessEqual(np.linalg.norm(choices['short']),np.linalg.norm(choices[k])+1e-9)
        np.testing.assert_allclose(choices['turn']@choices['turn'].T,a@a.T,atol=1e-9)
        np.testing.assert_allclose(choices['turn']@x.T,stats['kept']*(a@x.T),atol=1e-9)
        with self.assertRaises(ValueError):
            corrections(a,x,x[:1])

    def test_antipodes(self):
        a=np.eye(9)[:4]
        run=rotate_verify(a,-a,np.eye(4))
        np.testing.assert_allclose(run['angles'],[np.pi,np.pi])
        self.assertLess(run['reverse'],1e-12)

if __name__=='__main__':unittest.main()
