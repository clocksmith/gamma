"""Toy alphabets, generated rows and failure paths only."""
import unittest
import numpy as np
import carrier,reference
from shell import Orbit,fp,units

class Cases(unittest.TestCase):
    def test_full_toy(self):
        for h,k in [(2,2),(3,2),(7,4),(36,10),(276,14)]:
            obj=Orbit(k,h)
            n=1<<k
            pairs=[(units(x)**2+units(y)**2,x,y) for x in range(h) for y in range(h)]
            best=sorted(pairs,key=lambda v:(-v[0],v[1:]))[:n]
            expected=sorted((x,y) for _,x,y in best)
            labels=np.arange(n,dtype='<u4')
            u,v=obj.unrank(labels)
            self.assertEqual(list(zip(u.tolist(),v.tolist())),expected)
            self.assertEqual(obj.rad2,best[-1][0])
            for mode in ('phase','sign','scalar'):
                seen=set()
                for r in range(4):
                    choices=np.full(n,r,dtype='u1')
                    wire=obj.encode(labels,choices,mode)
                    if mode=='phase' and r:
                        a=fp(wire)
                        self.assertTrue(np.array_equal(a[:,0],-prev[:,1]))
                        self.assertTrue(np.array_equal(a[:,1],prev[:,0]))
                    prev=fp(wire)
                    seen.update(map(tuple,wire.tolist()))
                    a,b=obj.decode(wire,mode)
                    self.assertTrue(np.array_equal(a,labels) and np.array_equal(choices,b))
                self.assertEqual(len(seen),4*n)
    def test_tamper(self):
        obj=Orbit(4,10)
        x=np.array([10,1],'<u2').reshape(1,2)
        with self.assertRaises(ValueError):obj.decode(x)
        with self.assertRaises(ValueError):obj.decode(np.zeros((1,2),'<u2'))
        with self.assertRaises(ValueError):obj.encode(np.arange(16,dtype='u4'),np.full(16,4,'u1'))
        with self.assertRaises(ValueError):obj.unrank(np.array([16],np.uint32))
    def test_compressor(self):
        rng=np.random.default_rng(50104)
        rng_data=rng.integers(0,65536,(6,2304),dtype='u2')
        e=np.clip(rng.integers(1,6,(6,2304),dtype='u2')+115,96,127)
        x=(rng_data & 32895)|(e<<7)
        x[0]=126<<7
        x[1,0:32]=np.arange(96,128,dtype='u2')<<7
        field,n=carrier.convert(x)
        for i,w in enumerate(x):
            self.assertEqual(reference.compress(w.tolist()),(field[i].tobytes(),n[i]))
        y,m=carrier.convert(carrier.collect(carrier.spread(field)),True)
        self.assertTrue(np.array_equal(x,y) and np.array_equal(n,m))
        field[1,-1]^=128
        with self.assertRaises(ValueError):carrier.convert(field,True)
        x[0,0]=80<<7
        with self.assertRaises(ValueError):carrier.convert(x)
        x[0]=np.tile(np.arange(96,128,dtype='u2')<<7,72)
        with self.assertRaises(ValueError):carrier.convert(x)

if __name__=='__main__':unittest.main()
