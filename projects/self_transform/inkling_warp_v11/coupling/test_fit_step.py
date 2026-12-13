import unittest
import numpy as np
import torch as t
import pair_map as p
import fit_step as f
from test_pair_map import bits,fixture

class FitTest(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(2)
        t.manual_seed(192831)
    def test_continuous_adjoint(self):
        n,d,h,w=9,7,14,12
        k=t.randn(n,d,w,dtype=t.float64)
        g=t.randn(n,d,h,dtype=t.float64)
        u=t.randn(h,dtype=t.float64)
        y=t.where(t.randn(n)>0,1,-1)
        old=t.randn(n,dtype=t.float64)
        for rank in (1,4):
            a,b=f.seed_factors(g,u,w,rank)
            if rank==1:self.assertTrue(t.equal(b[:,0],u))
            else:t.testing.assert_close(b.T@b,t.eye(4,dtype=b.dtype))
            ab=(t.randn_like(a),b)
            def scores(x,z):
                return (((k@x.T)@z.T)*g).sum((1,2))
            expected=t.autograd.functional.jacobian(scores,ab)
            actual=f.derivatives(k,g,ab)
            for x,z in zip(expected,actual,strict=True):t.testing.assert_close(x,z)
            (a2,b2),r=f.continuous(old,y,k,g,(a,b))
            self.assertLess(r['predicted'],f.losses(old,y)['cost'])
            if rank==1:
                self.assertTrue(t.equal(b,b2))
                self.assertLessEqual(float(a2.norm()),w**.5+1e-8)
    def test_sweep(self):
        n,pairs=17,21
        scores=t.randn(n,dtype=t.float64)
        gold=t.where(scores<0,1,-1)
        v=t.randn(n,pairs,4,dtype=t.float64)
        code,z=f.sweep(scores,gold,v,None,0)
        pred=scores+v[:,np.arange(pairs),code.astype("i8")].sum(1)
        self.assertAlmostEqual(f.losses(pred,gold)['cost'],z['predicted'])
        nxt,w=f.sweep(pred,gold,v,code,1)
        self.assertLessEqual(w['predicted'],z['predicted']+1e-10)
        final=scores+v[:,np.arange(pairs),nxt.astype("i8")].sum(1)
        self.assertAlmostEqual(w['predicted'],f.losses(final,gold)['cost'])
        stay,c=f.sweep(pred,gold,t.zeros_like(v),code,3)
        self.assertTrue(np.array_equal(stay,code))
        self.assertEqual(c['coordinates'],0)
    def test_full_contraction(self):
        model=fixture()
        writer=p.Writer(model)
        u,_=p.row_factor(model.m.head)
        scale=model.scale[23]
        k=t.randn(3,7,p.W,dtype=t.float64)
        g=t.randn(3,7,p.H,dtype=t.float64)
        work=model.m.layers[23][p.MAT]
        base=k@work.double().T
        for mode in p.NAMES:
            table=f.contract(k,g,u.double()*scale[:,0],model.q[23],u,mode)
            for choice in (bits(),bits()^3):
                est=table[:,np.arange(p.W//2),choice.astype("i8")].sum(1)
                packet=writer.packet(mode,choice)
                writer.move(packet)
                new=k@work.double().T
                obs=((new-base)*g).sum((1,2))
                t.testing.assert_close(est,obs,rtol=1e-10,atol=1e-10)
                writer.move(packet,True)
    def test_continuous_limit(self):
        k=t.randn(10,7,5)
        g=t.randn(10,7,4)*1e-6
        u=t.randn(4)
        (a,b),_=f.continuous(t.zeros(10),t.ones(10),k,g,f.seed_factors(g,u,5,1))
        self.assertAlmostEqual(float(a.norm()),5**.5,places=5)
