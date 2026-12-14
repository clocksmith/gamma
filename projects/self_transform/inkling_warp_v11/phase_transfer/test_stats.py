import unittest
import numpy as np
from judge import binomial,holm,cluster_lower,paired


class Evaluation(unittest.TestCase):
    def test_p(self):
        self.assertEqual(binomial(6,0),1/64)
        self.assertEqual(binomial(0,0),1)
        self.assertEqual(binomial(3,1),5/16)
        self.assertEqual(list(holm({0:.003,1:.0005,2:.001,3:.002}).values()),[.002,.003,.004,.004])
        self.assertEqual(paired(np.array([1,-1,1,-1,0]),np.array([0,0,1,2,0])),
                         dict(won=1,tied=1,lost=1,p=.75))

    def test_bounds(self):
        u=np.arange(12)%4
        r={'one':np.ones(len(u)),'other':np.zeros(len(u))}
        self.assertEqual(cluster_lower(r,u,'one',['other'])['lower'],1)
        r['same']=r['one']
        self.assertEqual(cluster_lower(r,u,'one',['other','same'])['lower'],0)


if __name__=='__main__':
    unittest.main()
