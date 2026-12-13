import unittest

import torch as t

from bitcode import (D,K,IDS,pack,parse,partition,xor_packet,digest_tensor,
                     reference,selected_sha,expanded,toggle)
from controls import encode_factors,factors,load_model,encode_classifier,encode_examples
from learn import sign_bits,train_vectors,regression,optimize,capped,balance,contrast


class Readout(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(1)
        t.manual_seed(97)
        self.head=(t.randn(max(IDS)+1,D)*.02).bfloat16()
        self.base=digest_tensor(self.head)
        self.h=t.randn(K,D)+.5
        self.y=t.arange(K)
        self.w=self.head[IDS].float()

    def test_words(self):
        # Include negative zeros, the smallest normal and a subnormal.
        self.head[IDS[4],:3].view(t.int16).copy_(t.tensor([-32768,128,1],dtype=t.int16))
        root=digest_tensor(self.head)
        for g,n in ((56,512),(248,2048),(2304,18496)):
            p=pack(root,t.rand(K,g)<.5)
            self.assertEqual(len(p),n)
            self.assertEqual(parse(root,p),g)
            hashes=[selected_sha(self.head),reference(self.head,root,p)]
            before=self.head[IDS].abs()
            toggle(self.head,root,p,*hashes)
            self.assertTrue(t.equal(before,self.head[IDS].abs()))
            toggle(self.head,root,p,*reversed(hashes))
            self.assertEqual(digest_tensor(self.head),root)

    def test_reject(self):
        root=self.base
        p=pack(root,t.ones(K,D,dtype=t.bool))
        d=selected_sha(self.head)
        for packet in [p[:-1],p[:70]+b'xx'+p[72:],p+b'x',b'',p[::-1],bytes(len(p))]:
            with self.assertRaises(ValueError):
                toggle(self.head,root,packet,d,d)
        with self.assertRaises(ValueError):
            toggle(self.head,root,p,'unknown',d)
        with self.assertRaises(ValueError):
            parse('00'*32,p)
        self.assertEqual(root,digest_tensor(self.head))

    def test_overlapping(self):
        a,b,c=[pack(self.base,t.rand(K,D)<.5) for _ in range(3)]
        states=[xor_packet(self.base,[a,b,c],i) for i in range(8)]
        self.assertEqual(xor_packet(self.base,partition(self.base,a),7),a)
        hashes=[reference(self.head,self.base,p) for p in states]
        self.assertEqual(hashes[0],selected_sha(self.head))
        left=0
        for x in [1,3,7,6,4,0]:
            toggle(self.head,self.base,states[left^x],hashes[left],hashes[x])
            left=x
        self.assertEqual(digest_tensor(self.head),self.base)

    def test_factor(self):
        for r,bits,expected in [(4,32,37952),(4,16,19008),(8,8,19072),(15,4,17944)]:
            a,b=t.randn(r,D),t.randn(K,r)
            p=encode_factors(self.base,a,b,bits)
            self.assertEqual(len(p),expected)
            x,y=factors(self.base,p)
            for q,v in zip((a,b),(x,y)):
                self.assertLess(float((q-v).abs().max()/q.abs().max()),1/(2**(bits-1)-1) if bits<16 else .001)
            f,mem=load_model(self.base,p,self.w)
            self.assertTrue(t.equal(f(self.h),capped(self.h@self.w.T+self.h@x.T@y.T)))
            with self.assertRaises(ValueError):
                factors(self.base,p[:-1])

    def test_balancing(self):
        # Test a constructed feasible case with an exact solution and empty groups.
        a=t.tensor([[5.,3.,1.,2.,1.]],dtype=t.float64)
        b=t.tensor([[1.,1.,1.,1.,0.]],dtype=t.float64)
        self.assertEqual(balance(a,b).tolist(),[[1.,1.,-1.,-1.,1.]])
        c,v=train_vectors(self.h,self.y,.3)
        for g in (56,248,D):
            flip=sign_bits(self.w,c,v,g)
            p=pack(self.base,flip)
            w=t.where(expanded(self.base,p),-self.w,self.w)
            orig=selected_sha(self.head)
            after=reference(self.head,self.base,p)
            toggle(self.head,self.base,p,orig,after)
            self.assertTrue(t.equal(self.head[IDS].float(),w))
            toggle(self.head,self.base,p,after,orig)

    def test_learn(self):
        c,v=train_vectors(self.h,self.y,.3)
        p=encode_classifier(self.base,v,-v@c)
        func,_=load_model(self.base,p,self.w)
        self.assertTrue(t.equal(func(self.h).argmax(1),self.y))
        p=encode_examples(self.base,self.h.repeat(8,1),self.y.repeat(8),0)
        nn,_=load_model(self.base,p,self.w)
        self.assertTrue(t.equal(nn(self.h).argmax(1),self.y))
        a,b=regression(self.h,self.y,self.w,.3)
        target=12*contrast(self.y)-self.h.double()@self.w.double().T
        lam=.3*((self.h.double()-self.h.double().mean(0))**2).sum()/len(self.h)
        expected=self.h.double().T@t.linalg.solve(self.h.double()@self.h.double().T+lam*t.eye(K,dtype=t.double),target)
        self.assertTrue(t.allclose(expected.T,(b@a).double(),atol=1e-6))
        for init in (None,(a,b)):
            x,y,trace=optimize(self.h,self.y,self.w,4,.003,init)
            self.assertLess(trace[-1][1],trace[0][1])
            self.assertTrue(trace[-1][0]==150)

if __name__=='__main__':
    unittest.main()
