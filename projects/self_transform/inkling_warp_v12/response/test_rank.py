"""Check the geometry analysis on known rank, zero movement and induced-rank examples."""
from __future__ import annotations
import unittest
from fractions import Fraction
import numpy as np
from matrix_rank import pivot,image,spectrum,P
from check_minor import check


class Test(unittest.TestCase):
    def test_minor(self):
        rng=np.random.default_rng(660626)
        for h,w,n in [(7,8,0),(8,7,1),(64,128,3),(128,128,127),(128,128,128)]:
            a=rng.integers(-60,61,(h,n))
            b=rng.integers(-80,80,(n,w))
            z=a@b
            cert=pivot(z)
            self.assertEqual(check(z,cert),n)
            alt=dict(cert,det=cert['det']^1)
            with self.assertRaises(ValueError):check(z,alt)
            if n:
                z[cert['rows'][0],cert['columns'][0]]+=1
                with self.assertRaises(ValueError):check(z,cert)
        # A multiple of the modulus has positive rational rank even when we return zero.
        z=P*np.eye(5,dtype=np.int32)
        self.assertEqual(check(z,pivot(z)),0)
        self.assertEqual(int(np.linalg.matrix_rank(z)),5)

    def test_spectrum(self):
        rng=np.random.default_rng(88)
        for a in (np.zeros((64,32)),np.eye(32),rng.normal(size=(64,38)),rng.normal(size=(22,47))):
            s=spectrum(a)
            singular=np.linalg.svd(a,compute_uv=False)**2
            self.assertAlmostEqual(s['energy'],singular.sum())
            for n,f in zip(s['ranks'],s['tail']):
                gold=singular[n:].sum()/max(sum(singular),1e-300)
                self.assertAlmostEqual(gold,f)
        v=np.arange(32)+1
        g=np.outer(v,v)
        self.assertLess(spectrum(g)['tail'][0],1e-12)
        g[0,0]=0
        self.assertEqual(check(g,pivot(g)),2)

    def test_grid(self):
        a=np.zeros((2304,3072),dtype=np.float32)
        b=a.copy()
        b[100,2]=2**-23
        b[100,11]=-1
        out=image(a,b)
        self.assertEqual(2,int(np.count_nonzero(out)))
        self.assertEqual(-8388608,int(out[100,11]))
        b[100,2]=2**-25
        with self.assertRaises(ValueError):image(a,b)


if __name__=='__main__':unittest.main()
