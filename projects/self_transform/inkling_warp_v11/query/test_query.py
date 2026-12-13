"""Check the torch writer and inverse against independently derived query hashes."""
import unittest
from types import SimpleNamespace as NS
import numpy as np
import torch as t
import reference as oracle
import qr as q

def make():
    x=t.randn(3072,2304).bfloat16().float()
    x[:,0]=1.0
    return x,NS(layers={23:{q.SITE:x}},d={'model.layers.23.'+q.SITE:x})

class Integer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):t.manual_seed(51023);t.set_num_threads(2)
    def test_writer(self):
        x,m=make()
        codes,scale,ref=oracle.make(x.numpy())
        a=q.Query(m)
        self.assertEqual(a.hashes(),(ref['codes'],ref['compute']))
        self.assertEqual(a.original,ref['raw'])
        words=np.random.default_rng(1729).integers(0,3,q.PAIRS)
        signs=np.array([0,-1,1],dtype='i4')[words].reshape(-1,1)
        b=q.packet(a.base,words)
        self.assertEqual(len(b),448)
        np.testing.assert_array_equal(q.parse(a.base,b),signs[:,0])
        r=a.move(b)
        edited=oracle.lift(codes,signs)
        self.assertEqual(r['roots'][0],oracle.digest(edited,scale))
        self.assertEqual(r['roots'][1],oracle.digest(edited.astype('f4')*scale))
        with self.assertRaises(ValueError):a.move(b)
        with self.assertRaises(ValueError):a.move(q.packet(a.base,(words+1)%3),True)
        s=a.move(b,True)
        self.assertEqual(s['roots'],(ref['codes'],ref['compute']))
        for code in [-1,3]:
            with self.assertRaises(ValueError):q.packet(a.base,words*0+code)
        extra=b[:32]+b'\xff'*384
        for invalid in (b[:-1],b[:-32]+bytes(32),extra+q.seal(a.base,extra)):
            with self.assertRaises(ValueError):a.move(invalid)
            self.assertEqual(a.hashes(),s['roots'])
    def test_preflight(self):
        _,m=make()
        a=q.Query(m)
        # Corrupt only the fixture's final pair while setting the matching hash.
        a.q[-1,:,80]=t.tensor([32767,-32768],dtype=t.int16)
        a.view[-2:,80]=a.q[-1,:,80]*a.scale[-1,0,0]
        a.base,a.compute=a.hashes()
        with self.assertRaises(OverflowError):a.move(q.packet(a.base,np.full(q.PAIRS,2)))
        self.assertEqual(a.hashes(),(a.base,a.compute))
    def test_rounding(self):
        x=t.arange(-32768,32768)
        for scale,k in [(1,16),(32,257)]:
            with self.subTest(k=k):
                exact=t.sign(x)*t.floor(x.abs().double()*scale/k+.5)
                self.assertTrue(t.equal(q.round_near(x*scale,k),exact))
        z=t.randint(-16384,16385,(40,2,2304),dtype=t.int16)
        for sign in [-1,0,1]:
            f=t.full((40,),sign)
            a=q.step(z,f)[0]
            b=q.step(a,-f)[0]
            self.assertTrue(t.equal(z,b))
if __name__=='__main__':unittest.main()
