"""Generated fixtures only. No checkpoint or public adapter is used here."""
import math,unittest
import numpy as np
import sources as src
from coords import LENGTH,LO,coord,ordered,starting
from serve_counts import portions

class Fixture(unittest.TestCase):
    def test_groups(self):
        rng=np.random.default_rng(81074)
        shapes=set()
        for w in [1024,2304,3072]:
            plane=rng.integers(0,31744,(64,w),dtype='u2')
            addr=src.addresses(plane)
            pairs=coord(plane)
            self.assertEqual(len(addr),2*(len(pairs)//4))
            v=plane.ravel()[pairs[:2*len(addr)].reshape(-1,4)]
            dims=LENGTH[v]
            cells=np.take_along_axis(v,np.argsort(dims,kind='stable'),axis=1)
            widths=LENGTH[cells]
            t=(widths==3).sum(1)
            shapes.update(t.tolist())
            coef=np.cumprod(np.c_[np.ones(len(t),'i4'),widths[:,:3]],axis=1)
            rank=((cells-LO[cells])*coef).sum(1)
            self.assertTrue(np.array_equal(addr,np.choose(t-2,[0,36,90])+rank))
        self.assertEqual(shapes,{2,3,4})

    def test_allocation(self):
        widths=np.array([0,1,201,33,10,45,47,0,19,31],dtype=np.int64)
        for length in range(1,int(widths.sum())+1):
            result=portions(length,widths)
            self.assertTrue(np.all(result<=widths))
            self.assertTrue(np.array_equal(np.cumsum(result),np.cumsum(widths)*length//widths.sum()))

    def test_order(self):
        rng=np.random.default_rng(31410)
        width=1024
        shape=(64,width)
        x=rng.standard_normal(shape,dtype=np.float32)*.007
        q=((x.view('u4')>>16)<<16).view('f4').astype('f2').view('u2')
        row=[]
        for r in (16,16,32,16):
            row.append({0:(rng.standard_normal((64,r),dtype=np.float32)*.003,
                                rng.standard_normal((r,width),dtype=np.float32)*.003)})
        for mask in [1,8,12,15]:
            d=src.delta(row,0,slice(0,64),width,mask)
            ref=np.zeros_like(d)
            for i,a in enumerate(row):
                if mask&(1<<i):
                    u,v=a[0]
                    z=np.zeros_like(d)
                    for j in range(len(v)):
                        z+=u[:,j,None].astype('f8')*v[j,None,:].astype('f8')
                    ref+=(1 if i==2 else 2)*z
            self.assertTrue(np.array_equal(ref,d))
            y,n,b=ordered(q,d)
            self.assertTrue(np.array_equal(y,(q.view('f2')+d).astype('f2').view('u2')))
            self.assertTrue(np.array_equal(q,starting(y,d,n,b)))

if __name__=='__main__':
    unittest.main()
