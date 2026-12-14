"""Run without a model or public parameters. Includes a full-size execution and negative cases."""
import math,unittest
import numpy as np
import torch as t
import fit_budget as ft
import responses as rp
import response_map as rm
import score_response as sc
from functions import SITES,PRIOR,MODES,HEAD,PAIRED,transform
from run_response import compile_all,sha,svd,squared_y

class Test(unittest.TestCase):
    def test_shapes(self):
        self.assertEqual(sc.ALL,MODES)
        self.assertEqual(sc.CANDIDATES,PAIRED)
        self.assertEqual(sc.SITES,SITES)
        self.assertEqual(sc.PRIOR,PRIOR)
        y=np.random.default_rng(1389).normal(size=(16,128))
        y[:,4:6]=0
        for name in HEAD:
            z=transform(name,y,np.arange(16))
            np.testing.assert_allclose(z[0],y[0],rtol=0.,atol=1.e-15)
            np.testing.assert_allclose(transform(name,z,np.arange(16),True),y,rtol=1.e-13,atol=1.e-14)
            if name in ('phase','twist'):
                np.testing.assert_allclose(np.square(z.reshape(-1,2)).sum(1),np.square(y.reshape(-1,2)).sum(1))

    def test_solver(self):
        rng=np.random.default_rng(145)
        y=rng.normal(size=(16,3072))/15
        x,g=rp.solvers(y)[1]
        rem=rng.normal(size=16)
        z=rng.normal(size=128)
        np.testing.assert_allclose(z-rem@g,np.linalg.solve(np.eye(128)+x.T@x,
                                   z+x.T@(x@z-rem)),rtol=1.e-12,atol=1.e-12)
        u,v=rng.normal(size=(15,6)),rng.normal(size=(6,3072))
        a,b=rng.normal(size=(15,3)),rng.normal(size=(3,3072))
        e=u@v-a@b
        self.assertTrue(math.isclose(rp.norm2(e)+rp.norm2(e@y.T),rp.loss(u,v,y,a,b),rel_tol=1.e-11))
        l,r,metric,rho=rp.target_basis(u,v,y)
        np.testing.assert_allclose(l@r,u@v,atol=1.e-11)
        self.assertTrue(math.isclose(rp.norm2(u@v),rp.norm2((u@v)@metric.T),rel_tol=1.e-11))

    def test_acceptance(self):
        for k,x,w,pass_ in [(7,.95,1.05,True),(6,.94,.92,False),(7,.98,.90,False),(7,.92,1.07,False)]:
            verdict=sc.decide(dict(wins=k,ratios=dict(response=x,weight=w)))
            self.assertEqual(verdict['pass_response'],pass_)

    def test_roundtrip(self):
        rng=np.random.default_rng(5871)
        a=t.tensor(rng.normal(size=(16,3072))*.003)
        b=t.tensor(rng.normal(size=(2304,16))*.003)
        u,v,d=svd(a,b,1.)
        target=(b@a).numpy()
        x=rng.normal(size=(48,3072))
        q=rng.integers(-16385,16385,size=(2304,3072),dtype=np.int16)
        s=np.full((2304,1),2.e-6,dtype=np.float32)
        root=sha(q,s)
        site=12
        bank,rec=compile_all(site,root,u,v,x)
        info=dict(initial=root,ss=rp.norm2(target),direct_sse=0.,energy=squared_y(target,x),arms={},**rec)
        for name,packet in bank.items():
            kind,l,r=rm.decode(packet,site,root)
            self.assertEqual(kind,name)
            z=rm.execute(packet,site,root,q,s,target,np.split(x,3))
            info['arms'][name]=z
            sc.inspect(info,info,name,None)
            err=(rm.bm.nint((l@r)/s)*s-target)
            self.assertTrue(math.isclose(rp.norm2(err),z['apply']['sse'],rel_tol=1.e-12))
            np.testing.assert_allclose(squared_y(err,x),z['apply']['errors'],rtol=1.e-12,atol=0)
            self.assertEqual(sha(q,s),root)
        p=bank['twist']
        for corrupt in [p[:-1],p[:340]+bytes([p[340]^1])+p[341:],rm.bind(p[:5]+b'\xfe'+p[6:-32],root)]:
            with self.assertRaises(ValueError):rm.transition(corrupt,site,root,q,s,root,1)
            self.assertEqual(sha(q,s),root)
        with self.assertRaises(ValueError):rm.transition(p,17,root,q,s,root,1)
        with self.assertRaises(ValueError):rm.transition(p,site,root,q,s,'00'*32,1)
        f=rm.transition(p,site,root,q,s,root,1)
        with self.assertRaisesRegex(ValueError,'inverse preflight'):
            rm.transition(bank['diagonal'],site,root,q,s,f['sha'],-1)
        self.assertEqual(sha(q,s),f['sha'])
        rm.transition(p,site,root,q,s,f['sha'],-1)
        # Force an overflow at the end after many valid tiles. The preflight must protect all earlier rows.
        _,l,r=rm.decode(p,site,root)
        inc=(l[-1]@r)/s[-1]
        j=int(np.argmax(abs(inc)))
        q[-1,j]=32767 if inc[j]>0 else -32768
        bound=sha(q,s)
        fresh=rm.bind(rm.prefix(site,bound,'twist',l.shape[1])+p[32:-32],bound)
        with self.assertRaisesRegex(ValueError,'overflow'):rm.transition(fresh,site,bound,q,s,bound,1)
        self.assertEqual(sha(q,s),bound)

if __name__=='__main__':
    t.set_num_threads(1)
    unittest.main()
