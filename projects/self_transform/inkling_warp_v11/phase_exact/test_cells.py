import unittest
import numpy as np
from fc import exact,execute,make,sha,M
from literal import brute,render

class TestCells(unittest.TestCase):
    def test_oracle(self):
        corners=[(0,0),(0,1),(1,-1),(-1,-1),(-M,M),(-M,-M),(M,-M),(M,M),
                 (M-1,M),(-M,M-1),(-93,733),(8125,16),(6,5)]
        extra=[(-32768,-32768),(32767,32767),(-32768,32767),(32767,-32768),(0,0)]
        rng=np.random.default_rng(1451)
        samples=[(z,w) for z in corners for w in extra]
        samples+=[(z,(z[0]+1,z[1]-2)) for z in corners]
        samples+=[(z,z) for z in corners]
        for jump in (8,400,16000):
            for _ in range(11):
                z=rng.integers(-M,M+1,size=2)
                samples.append((z,z+rng.integers(-jump,jump,size=2)))
        for z,w in samples:
            q=np.array([[*z,*z]],dtype='<i2')
            target=np.array([[*w,*w]],dtype='<i2')
            a,b,r,ss,_=exact(q,target)
            direct=render(q,a,None)
            broad=render(q,b,r)
            left,right=brute(z,w)
            self.assertEqual([2*left,2*right],ss.ravel().tolist())
            for goal,y in zip((left,right),(direct,broad),strict=True):
                self.assertEqual(int(((y.astype('i8')-target)**2).sum()),2*goal)
    def test_roundtrip(self):
        rng=np.random.default_rng(4312)
        q=rng.integers(-M,M+1,(3,128),dtype='<i2')
        s=np.ones((3,1),dtype='<f4')
        target=rng.integers(-32768,32768,q.shape,dtype='<i2')
        start=sha(q,s)
        a,b,r,ss,_=exact(q,target)
        for t,g in ((a,None),(b,r)):
            out=render(q,t,g)
            packet=make(start,q,t,g)
            result=execute(q,s,start,start,packet,1)
            np.testing.assert_array_equal(q,out)
            execute(q,s,start,result['after'],packet,-1)
            self.assertEqual(start,sha(q,s))
    def test_reject(self):
        q=np.array([[5,7,M,-M]],dtype='<i2')
        s=np.ones((1,1),dtype='<f4')
        start=sha(q,s)
        packet=make(start,q,np.array([275,M],dtype='<i2'))
        for bad in [packet,packet[:-1],b'-'+packet[1:]]:
            with self.assertRaises(ValueError):execute(q,s,start,start,bad,1)
            self.assertEqual(start,sha(q,s))
        with self.assertRaises(ValueError):make(start,q,np.array([0,M+1],dtype='<i2'))
        q[-1,-1]=M+1
        with self.assertRaises(ValueError):exact(q,q)
if __name__=='__main__':unittest.main()
