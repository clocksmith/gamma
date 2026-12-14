import unittest
import numpy as np
from types import SimpleNamespace
import torch as t
import qr
from guard_grid import delta,apply,exact

class IntegerChecks(unittest.TestCase):
    def test_round(self):
        a=np.zeros((4,9))
        b=np.ones((1,4))
        a[0]=np.arange(-4,5)+.5
        a[3,0]=2**-71
        a[3,3]=-2**-100
        scale=np.ones(1)
        s,n=delta(a,b,scale)
        self.assertEqual(n,9)
        self.assertEqual(list(s[0]),[exact(a[:,i],b[0],1) for i in range(9)])
        self.assertEqual(s[0,0],-3)
        self.assertEqual(s[0,3],-1)

    def test_merge(self):
        gen=np.random.default_rng(54)
        w=t.tensor(gen.normal(size=(qr.OUTPUT,qr.WIDTH)),dtype=t.float32)
        live=qr.Query(SimpleNamespace(layers={23:{qr.SITE:w}},d={'model.layers.23.'+qr.SITE:w}))
        a=gen.normal(size=(4,qr.WIDTH)).astype('<f4')
        b=gen.normal(size=(qr.OUTPUT,4)).astype('<f4')*.005
        good=a.tobytes()+b.tobytes()
        base=live.hashes()
        result=apply(live,good)
        self.assertNotEqual(live.hashes(),base)
        self.assertGreater(result['changed'],1000)
        with self.assertRaises(ValueError):apply(live,good[:-1],True)
        undo=apply(live,good,True)
        self.assertEqual(result['field'],undo['field'])
        self.assertEqual(live.hashes(),base)
        b[-1]=250
        with self.assertRaisesRegex(ValueError,'overflow'):apply(live,a.tobytes()+b.tobytes())
        self.assertEqual(live.hashes(),base)
        self.assertIsNone(live.current)
        b[5]=np.nan
        with self.assertRaises(ValueError):apply(live,a.tobytes()+b.tobytes())
        self.assertEqual(live.hashes(),base)

if __name__=='__main__':unittest.main()
