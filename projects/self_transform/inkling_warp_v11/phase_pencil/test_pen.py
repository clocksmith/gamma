import unittest,random,json,math
import numpy as np
import exact,second,planes


class Tests(unittest.TestCase):
    def fixture(self,p,q,kind,r,k):
        f=exact.polynomial(p,q)
        first=exact.count(f)
        second.modular(p,q,f)
        second.agree(f,first)
        self.assertEqual(second.count_roots(f),(kind,r,k))
        return f

    def test_root_kinds(self):
        i=[[1,0],[0,1]]
        j=[[0,-1],[1,0]]
        self.assertEqual(self.fixture(i,j,'simple',0,1),[1,0,1])
        self.fixture(j,[[1,0],[0,0]],'repeated',None,None)
        self.fixture([[1,0],[0,0]],j,'singular',None,None)
        self.fixture(i,[[3,1],[1,3]],'simple',2,0)
        self.fixture(i,i,'repeated',None,None)
        self.assertEqual(second.inertia([[0,2],[2,0]]),(1,1,0))
        with self.assertRaises(ArithmeticError):second.modular(i,j,[1,-1,1])
        with self.assertRaises(ArithmeticError):second.agree([1,0,1],dict(status='simple',real=2,planes=0))

    def test_conjugate_choice(self):
        p=np.eye(6)
        q=np.diag([1.,2.,-3.,-4.,0.,0.])
        q[-2,-1]=2.
        q[-1,-2]=-2.
        rng=np.random.default_rng(345)
        l,r=[rng.integers(-4,5,size=p.shape) for _ in range(2)]
        p=l@p@r
        q=l@q@r
        self.fixture(p.astype(int).tolist(),q.astype(int).tolist(),'simple',4,1)
        x,block,z,first=planes.packet(p,q,1)
        self.assertTrue(first['ok'])
        self.assertTrue(planes.secular(p,q,x,z)['ok'])
        self.assertGreater(np.max(np.abs(block-block.T)),0.)

    def test_random(self):
        rng=random.Random(2344)
        for n in range(1,8):
            for _ in range(4):
                p,q=[[[rng.randint(-10,10) for _ in range(n)] for _ in range(n)] for _ in range(2)]
                f=exact.polynomial(p,q)
                a=exact.count(f)
                second.agree(f,a)
                second.modular(p,q,f)

    def test_reduction(self):
        rng=np.random.default_rng(91415)
        for n,m,r in [(3,5,4),(5,7,6),(20,32,16)]:
            def draw(k):
                x,y=rng.normal(size=(68,k)),rng.normal(size=(k,75))
                return x/np.linalg.norm(x@y),y
            a,b=draw(n),draw(m)
            s=planes.trial(a,b,r)
            json.dumps(s,allow_nan=False)
            ref=[x@y for x,y in (a,b)]
            for op,key in [(np.hstack,'left'),(np.vstack,'right')]:
                v=np.linalg.svd(op(ref),compute_uv=False)[:r]
                self.assertAlmostEqual(s[key],v@v)
            self.assertGreaterEqual(s['upper']+1.e-11,s['energy'])
            self.assertAlmostEqual(2-s['energy'],sum(s['errors']))
            self.assertTrue(all(math.isfinite(z) for z in s['errors']))


if __name__=='__main__':unittest.main()
