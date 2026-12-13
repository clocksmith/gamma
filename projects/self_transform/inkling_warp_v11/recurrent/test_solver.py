import unittest,torch as t
from recurrent import solver

class Test(unittest.TestCase):
    def setUp(self):
        t.manual_seed(4375)
    def test_dense(self):
        w=t.randn(18,26,dtype=t.float64)
        g=t.randn_like(w)
        (a,b),d=solver.initialize(w,g)
        self.assertEqual(a.shape,(4,26))
        self.assertEqual(b.shape,(18,4))
        self.assertAlmostEqual(d['relative'],.01,12)
        self.assertLess(d['slope'],0)
        s=t.linalg.svdvals(g)
        self.assertAlmostEqual(d['energy'],float(s[:4].square().sum()/s.square().sum()),12)
        # Equal to the best rank-four descent at the specified norm.
        self.assertAlmostEqual(d['slope'],-.01*float(w.norm()*s[:4].norm()),10)
        with self.assertRaises(ValueError):solver.initialize(w,g*0)
    def test_first_grad(self):
        w=t.randn(14,10,dtype=t.float64)
        key=t.randn(17,10,dtype=t.float64)
        b0=t.zeros(14,4,dtype=w.dtype,requires_grad=True)
        a0=t.randn(4,10,dtype=w.dtype,requires_grad=True)
        def f(matrix):
            return solver.loss((key@matrix.T).sum(1),t.ones(17),17)
        f(w+b0@a0).backward()
        self.assertEqual(float(a0.grad.norm()),0.)
        self.assertGreater(float(b0.grad.norm()),0.)
        g=t.autograd.grad(f(w.requires_grad_()),w)[0]
        (a,b),_=solver.initialize(w,g)
        f(w+b@a).backward()
        self.assertGreater(min(solver.norms({17:(a,b)})[17]),0.)
    def test_fullbatch(self):
        v=t.tensor([1.,2.,-5.],requires_grad=True)
        y=t.tensor([-1.,1.,1.])
        dense=t.autograd.grad(solver.loss(v,y,len(v)),v)[0]
        for i in range(3):solver.loss(v[i:i+1],y[i:i+1],3).backward()
        t.testing.assert_close(v.grad,dense)
    def test_shared(self):
        w=t.randn(12,6,requires_grad=True)
        k=t.randn(3,21,6)
        g=t.randn(3,21,12)
        agg=sum(((x@w.T)*v).sum() for x,v in zip(k,g))
        agg.backward()
        t.testing.assert_close(w.grad,sum(v.T@x for x,v in zip(k,g)),atol=1.e-5,rtol=1.e-5)
    def test_order(self):
        r=[dict(pair=i//2,gold='YES' if i%2 else 'NO') for i in range(6)]
        d=solver.summarize(r,[0.,1.,1.,3.,1.,1.])
        self.assertEqual((d['correct'],d['ordered'],d['complete']),(4,2,1))
    def test_schedule(self):
        rates=[solver.lr(i) for i in range(25)]
        self.assertEqual(rates[0],.005)
        self.assertGreater(rates[-1],0.)
        self.assertEqual(len(set(rates)),25)
        self.assertEqual(rates,sorted(rates,reverse=True))
