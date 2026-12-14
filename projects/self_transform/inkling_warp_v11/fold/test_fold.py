import hashlib
import unittest
import numpy as np

import calibrate as c
from foldcode import (D,K,BANK,LOCAL,change,decode,digest,encode,fold,unfold)


class Transform(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(436)
        self.w=(rng.integers(14800,16000,(K,D),dtype=np.uint16)|
                (rng.integers(0,2,(K,D),dtype=np.uint16)<<15))
        self.indices=rng.integers(0,len(BANK),(K,D//8),dtype=np.uint8)

    def test_all_words(self):
        w=np.arange(65536,dtype=np.uint16)
        self.assertTrue(np.array_equal(unfold(fold(w)),w))
        self.assertEqual(np.unique(fold(w)).size,65536)

    def test_codes(self):
        self.assertEqual(len(BANK),241)
        self.assertEqual(len(np.unique(BANK,axis=0)),len(BANK))
        self.assertTrue(np.all((BANK[1:]**2).sum(1)==8))
        for q in range(241):
            self.indices[0,q]=q
        root=digest(self.w)
        p=encode(root,self.indices)
        self.assertEqual(len(p),18496)
        active=change(self.w,root,p,root)
        self.assertNotEqual(root,active['sha'])
        wrong=encode(root,self.indices[::-1])
        with self.assertRaises((ValueError,OverflowError)):
            change(self.w,root,wrong,active['sha'],True)
        self.assertEqual(digest(self.w),active['sha'])
        inverse=change(self.w,root,p,active['sha'],True)
        self.assertEqual(inverse['sha'],root)

    def test_overflow_last_word(self):
        self.w[-1,-1]=0
        self.indices[-1,-1]=np.where(BANK[:,-1]==-2)[0][0]
        root=digest(self.w)
        with self.assertRaises(OverflowError):
            change(self.w,root,encode(root,self.indices),root)
        self.assertEqual(digest(self.w),root)

    def test_invalid(self):
        root=digest(self.w)
        p=encode(root,self.indices)
        bad=p[64:-1]+bytes([241])
        for q in [p+b'0',p[:-1],bytes(len(p)),p[:32]+hashlib.sha256(p[:32]+bad).digest()+bad]:
            with self.assertRaises(ValueError):
                change(self.w,root,q,root)
        with self.assertRaises(ValueError):
            change(self.w,root,p,root,rows=LOCAL[::-1])
        self.assertEqual(digest(self.w),root)

    def test_moments(self):
        self.w[0,:5]=[128,0,1,32768,0x7f7f]
        n,err,*_=c.moments(self.w)
        x=(self.w.astype('<u4')<<16).view('<f4').astype(np.float64)
        s=((x-x.mean(0))**2).sum()
        self.assertAlmostEqual((n/(64*2**266))/s,1,places=12)
        z=fold(self.w)
        self.assertEqual(err,64*((z-z.mean(0))**2).sum())

    def test_diagnostics(self):
        r=c.measure(self.w)
        for key,bound in r['bounds']['guaranteed_relative_error'].items():
            self.assertLessEqual(bound,r['diagnostic_best_relative_error'][key]+1.e-12)
        self.assertTrue(r['all_actions_supported'])


if __name__=='__main__':
    unittest.main()
