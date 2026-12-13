import itertools,unittest
import numpy as np
import check,bound as b

class Proof(unittest.TestCase):
    def test_seed(self):
        r=np.zeros((2304,3072),'i2')
        r[0,1]=-4096
        r[5,25]=4096
        r[60,3]=4095
        cases=dict(b.masks(r))
        for k,x in check.masks(r):
            self.assertTrue(np.array_equal(cases[k],x))
        self.assertEqual(int(cases['coupling'].sum()),2)

    def test_half_units(self):
        u=np.zeros((2,2304),'<f2')
        u[0,0]=1
        u[0,1]=-1
        first,second,*tail=b.amplitudes(u).tolist()
        self.assertEqual((first,second),(543,-543))
        self.assertFalse(any(tail))

    def test_replay(self):
        gen=np.random.default_rng(9011202)
        for size in [(8,7),(102,8),(16,39),(7,38),(19,2),(18,1)]:
            d=gen.integers(-1000,1000,size[0])
            d[2]=0
            for m in (gen.random(size)>.5,np.ones(size,bool),np.zeros(size,bool)):
                a=b.certify(m,d,7000000)
                non=d!=0
                self.assertEqual(check.column_rank(m[non]),a['binary_rank'])
                self.assertEqual(check.gram(m[non],d[non].tolist()),(a['trace'],a['square_sum']))
                self.assertLessEqual(a['binary_rank'],np.linalg.matrix_rank(d[:,None]*(1.-2.*m)))

    def test_accurate_floor(self):
        rng=np.random.default_rng(5234)
        n=6
        d=rng.integers(-9,10,13)
        m=rng.random((13,n))<.25
        m2=rng.random((13,n))<.5
        a=b.certify(m,d,40000)
        for signs in itertools.product((-1,1),repeat=n):
            s=np.asarray(signs)
            delta=np.hstack([d[:,None]*(1-2.*m)*s,d[:,None]*(1-2.*(m2^(s>0)))])
            self.assertEqual(float(a['energy']),np.sum(delta**2))
            vals=np.linalg.svd(delta,compute_uv=False)
            for r in b.RANKS:
                best=np.linalg.norm(vals[r:])/np.linalg.norm(vals)
                lo=a['limits'][str(r)]['exact_floor']/b.FIXED
                self.assertGreaterEqual(best+1e-14,lo)
        self.assertGreater(a['limits']['1']['exact_floor'],0)

    def test_boundaries(self):
        for top in range(100):
            for bot in range(1,20):
                x=b.ceil_sqrt_div(top,bot)
                self.assertGreaterEqual(x*x*bot,top)
                self.assertTrue(x==0 or (x-1)**2*bot<top)

if __name__=='__main__':unittest.main()
