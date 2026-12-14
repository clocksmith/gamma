import itertools,unittest
import numpy as np
import torch as t
from pt_code import MODES,RATES,SIZE,expand,load_table
from pt_check import path_minimum,unpack
from pt_train import initial,pack,surrogate
from path_dp import solve,edges,restore

def enumerate_path(x,z,w):
    for seq in itertools.product(range(w),repeat=len(x)):
        state=0
        score=0.
        for y,k in zip(x,seq):
            score+=sum(float(a)**2 for a in z[state,k]-y)
            state=(state*w+k)%16
        yield score

class Check(unittest.TestCase):
    def setUp(self):
        self.rng=np.random.default_rng(3595)
        t.set_num_threads(1)
    def test_decoder(self):
        for mode in MODES:
            c,p=initial(mode)
            with t.no_grad():p.copy_(t.from_numpy(self.rng.uniform(-1.9,1.9,size=p.shape)))
            code=pack(mode,c,p)
            self.assertEqual(len(code),SIZE[mode])
            for b in RATES:
                g=load_table(code,mode)[b]
                np.testing.assert_array_equal(g,unpack(code,mode,b))
                approx=surrogate(mode,b,t.round(c*4096)/4096,t.round(p*64)/64)
                self.assertLessEqual(float(abs(approx.detach().numpy()-g).max()),.500001/4096)
    def test_small(self):
        for b,length in [(1,5),(2,3),(3,2)]:
            w=4**b
            tab=self.rng.normal(size=(16,w,2))
            x=self.rng.normal(size=(4,length,2))
            ids,cost=solve(x,tab,b)
            actual=np.square(restore(ids,b,tab)-x).sum((1,2))
            opt=np.array([min(enumerate_path(v,tab,w)) for v in x])
            np.testing.assert_allclose(actual,opt,atol=1.e-13,rtol=0)
            np.testing.assert_allclose(actual,cost,atol=1.e-13,rtol=0)
            c0,c1=path_minimum(x,tab)
            np.testing.assert_array_equal(c0,ids)
            np.testing.assert_allclose(c1,cost,atol=1.e-13,rtol=0)
    def test_ties(self):
        for b in RATES:
            x=np.zeros((8,22,2))
            tab=np.ones((16,4**b,2))
            labels,score=solve(x,tab,b,1.5)
            self.assertFalse(labels.any())
            self.assertTrue(np.all(score==22*4.5))
    def test_paths(self):
        for b in RATES:
            x=self.rng.normal(size=(11,43,2))
            tab=self.rng.normal(size=(16,4**b,2))
            out=solve(x,tab,b)
            ref=path_minimum(x,tab)
            for a,c in zip(out,ref,strict=True):np.testing.assert_array_equal(a,c)
    def test_gradient(self):
        # A fresh shortest path for each perturbation. The central active path must stay fixed.
        x=self.rng.normal(size=(4,8,2))
        for mode in MODES:
            c,p=initial(mode)
            with t.no_grad():p.copy_(t.from_numpy(self.rng.uniform(-.5,.5,size=p.shape)))
            dc,dp=[t.from_numpy(self.rng.standard_normal(q.shape)) for q in (c,p)]
            def loss(e):
                z=surrogate(mode,2,c+e*dc,p+e*dp)
                path,score=solve(x,z.detach().numpy(),2)
                obj=(z.reshape(-1,2)[t.from_numpy(edges(path,2))]-t.from_numpy(x)).square().mean()
                return path,obj
            path,center=loss(0.)
            center.backward()
            d=float((c.grad*dc).sum())
            if p.grad is not None:d+=float((p.grad*dp).sum())
            eps=1.e-7
            pl,lo=loss(-eps)
            pr,hi=loss(eps)
            np.testing.assert_array_equal(pl,path)
            np.testing.assert_array_equal(pr,path)
            self.assertAlmostEqual(d,float(((hi-lo)/(2*eps)).detach()),places=7)
    def test_reject(self):
        with self.assertRaises(ValueError):expand(bytes(10),'twist',1)
        with self.assertRaises(ValueError):expand(bytes([127])*432,'lift',2)
        with self.assertRaises(ValueError):solve(np.ones((1,2,2)),np.ones((16,4,2)),1,float('nan'))
        with self.assertRaises(ValueError):solve(np.ones((1,2,2)),np.ones((16,4,2)),3)
        with self.assertRaises(ValueError):edges(np.array([4],dtype='u1'),1)
if __name__=='__main__':unittest.main()
