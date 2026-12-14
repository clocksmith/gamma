"""Generated frequencies. No model histograms."""
import unittest, warnings
import numpy as np
import choose,certificate


class Check(unittest.TestCase):
    def test_dual(self):
        c=certificate
        unit=np.array([[2,0],[0,1]],'i8')
        ids=np.array([[0,1]],'i4')
        x=np.array([1,2],'i8')
        price=np.array([2*c.DEG]*2,'i8')
        self.assertEqual(c.maximum(price,x,unit,ids),4)
        price[0]+=1
        with self.assertRaises(ValueError):c.maximum(price,x,unit,ids)

    def test_pack(self):
        for n in (36,54,81):
            v=np.random.default_rng(12).integers(0,3,(n,4))
            c=np.arange(n)%16
            self.assertEqual(certificate.decode(v,choose.pack(v,c)),c.tolist())

    def test_uniform(self):
        v=choose.Cells(2,choose.read('../phase_four/classes.json')[0])
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            a=v.solve(np.ones(36,'i8'),0)
            b=v.solve(np.arange(36,dtype='i8'),0)
        self.assertEqual((a['lower'],a['upper']),(1048,1048))
        self.assertLessEqual(b['lower'],b['upper'])
        self.assertLessEqual(b['upper'],b['ordinary'])


if __name__=='__main__':unittest.main()
