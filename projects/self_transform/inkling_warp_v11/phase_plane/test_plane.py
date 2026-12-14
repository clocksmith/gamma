"""Self-contained tests including accepted and rejected noncanonical rows."""
import unittest
import numpy as np
import dense as d
import oracle as o

class PlaneTest(unittest.TestCase):
    def setUp(self):
        self.r=np.random.default_rng(66172)
        self.src=self.r.integers(-12500,12500,(37,d.W),dtype='i2')
        self.desc=self.r.integers(0,192,(37,17),dtype='u1')
        self.desc[:,16]=self.r.integers(1,129,len(self.desc))
        self.e=self.r.integers(-90,90,self.src.shape,dtype='i4')

    def one(self,q,e,desc,fixed,sign):
        want,bad=o.rotate(q,e,desc,fixed,sign)
        key=d.hashit(q)
        self.assertEqual(d.apply(q,e,desc,fixed,sign,False),int(bad.argmax()+1) if bad.any() else 0)
        self.assertEqual(d.hashit(q),key)
        if bad.any():return False
        self.assertEqual(d.apply(q,e,desc,fixed,sign,True),0)
        self.assertTrue(np.array_equal(q,want))
        self.assertEqual(d.apply(q,e,desc,fixed,-sign,False),0)
        self.assertEqual(d.apply(q,e,desc,fixed,-sign,True),0)
        self.assertEqual(d.hashit(q),key)
        return True

    def test_noncanonical(self):
        for fixed in (False,True):
            for direction in (1,-1):
                for fac in (0,1,13,141,720):
                    e=self.e*fac
                    passed=self.one(self.src,e,self.desc,fixed,direction)
                    self.assertEqual(passed,fac<=13)
                    if not passed:
                        _,bad=o.rotate(self.src,e,self.desc,fixed,direction)
                        self.assertTrue(self.one(self.src[~bad],e[~bad],self.desc[~bad],fixed,direction))
        self.assertEqual(o.half(np.arange(-5,6),2).tolist(),[-3,-2,-2,-1,-1,0,1,1,2,2,3])

    def test_rounding_ties(self):
        # Below the cutoff, even the positive increments round to zero.
        q=np.zeros_like(self.src)
        q[:,::192]=1000
        p=np.zeros_like(self.desc)
        p[:,16]=8
        e=np.zeros_like(self.e)
        e[:,::192]=np.tile([1,0,0,0],4)
        w,_=o.rotate(q,e,p)
        self.assertTrue((w[:,::192].sum(1)==q[:,::192].sum(1)).all())
        self.assertTrue(np.array_equal(w,q))
        self.assertTrue(self.one(q,e,p,True,1))
        self.assertTrue(self.one(-q,e,p,False,-1))
        # Test symmetric fractions on both sides of zero.
        e[:,::192]=np.tile([1,0],8)
        q[:,::192]=512
        w,_=o.rotate(q,e,p)
        self.assertTrue((w[0,::192]-q[0,::192]==0).all())
        self.assertTrue(self.one(q,e,p,False,1))

    def test_balanced_tie_cutoff(self):
        # Every selected residue is equal at the middle step. A stable tie break
        # chooses the lowest twelve addresses, even during inverse evaluation.
        q=np.zeros_like(self.src)
        p=np.zeros_like(self.desc)
        p[:,16]=1
        q[:,::192]=128
        q[:,0]=129
        e=np.zeros_like(self.e)
        e[:,::192]=np.tile([1,0,0,0],4)
        # 12²*4 + 4²*12 + 16²*(22²+5²) = 131072.
        # Thus the multiplier is exactly 1/16 and all residues are 3/4.
        e[:,1:3]=[22,5]
        w,_=o.rotate(q,e,p)
        self.assertTrue(self.one(q,e,p,False,1))
        self.assertTrue(np.array_equal(w[0,::192]-q[0,::192],[1,0,0,0]*3+[0,-1,-1,-1]))
        self.assertTrue(np.array_equal(w[0,1:3],[22,5]))

    def test_overflow(self):
        q=np.zeros_like(self.src)
        q[-1,::192]=32767
        q[-1,1]=32767
        dd=np.zeros_like(self.e)
        dd[-1,1]=1000
        a=self.desc.copy()
        a[:,16]=128
        self.assertFalse(self.one(q,dd,a,True,1))
        dd[0,1]=65536
        with self.assertRaises(ValueError):d.apply(q,dd,a,True,1,False)
        a[0,1]=200
        with self.assertRaises(ValueError):d.apply(q,self.e,a,True,-1,False)

    def test_stack(self):
        q=self.src
        a,b=self.e,np.roll(self.e,7,axis=1)
        def run(field,i):
            w,bad=o.rotate(q,field,self.desc,False,i)
            self.assertFalse(bad.any())
            for commit in [False,True]:self.assertEqual(d.apply(q,field,self.desc,False,i,commit),0)
            self.assertTrue(np.array_equal(q,w))
            return d.hashit(q)
        root=d.hashit(q)
        hb=run(b,1)
        self.assertEqual(run(b,-1),root)
        ha=run(a,1)
        hab=run(b,1)
        self.assertEqual(run(b,-1),ha)
        self.assertEqual(run(a,-1),root)
        self.assertEqual(run(b,1),hb)
        self.assertNotEqual(run(a,1),hab)
        self.assertEqual(run(a,-1),hb)
        self.assertEqual(run(b,-1),root)

    def test_full_transaction(self):
        q=self.r.integers(-16384,16385,(d.H,d.W),dtype='i2')
        q[:,0]=16384
        s=np.full((d.H,1),2**-12,dtype='f4')
        root=d.hashit(q,s)
        axis=d.choose(q,root,17)
        o.ref_axis(q,d.expand(axis,root,17))
        self.assertEqual(len(axis),39232)
        a=np.full((d.H,1),1.,dtype='f8')
        b=np.full((1,d.W),1/1024,dtype='f8')
        b[0,0]=0
        a.flags.writeable=b.flags.writeable=False
        def go(previous,side,source=(a,b),mod=axis,site=17):
            return d.move(q,s,site,root,previous,mod,'full',None,side,source)
        with self.assertRaises(ValueError):go(root,1,site=16)
        with self.assertRaises(ValueError):go(root,1,mod=axis[:-1])
        with self.assertRaises(ValueError):go(root,1,source=(a.copy(),b))
        with self.assertRaises(ValueError):go(root,1,mod=axis[:191]+bytes([axis[191]^1])+axis[192:])
        h,x=go(root,1)
        self.assertIsNone(x['rejected'])
        self.assertNotEqual(h,root)
        with self.assertRaises(ValueError):go(root,1)
        self.assertEqual(go(h,-1)[0],root)
        q[-1,1]=32767
        old=d.hashit(q,s)
        a1=np.zeros_like(a)
        a1[-1]=1
        b1=np.zeros_like(b)
        b1[0,1]=1
        a1.flags.writeable=b1.flags.writeable=False
        h,x=go(old,1,(a1,b1))
        self.assertEqual(x['rejected'],d.H-1)
        self.assertEqual(h,old)

if __name__=='__main__':unittest.main()
