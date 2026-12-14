import unittest,itertools,math
import numpy as np
import choices as ch
import grade
import native as n
from audit import audit,intervals

class Tests(unittest.TestCase):
    def test_alphabet_and_ties(self):
        w=n.ALPH.copy()[None,:]
        for shift in (0.,-0.,.25,-.25,2.**-25,-2.**-25,3*2.**-25,1/3000,-1/3000,1e-18):
            d=np.full(w.shape,shift)
            y,f,m,v,mask,sub,snap=n.inspect(w,d,4)
            intervals(w,d,y,f,m,v,mask)
            _,counts=np.unique(y,return_counts=True)
            self.assertEqual(int(counts.max()),m.max())
            other=y.copy()
            other[mask!=0]^=1
            z,l,c,_,free=n.inspect(other,d,1)
            for a,b in zip((z,l,c,free),(y,f,m,mask)):np.testing.assert_array_equal(a,b)
            scalar=n.tile(w,d,'scalar',False)
            np.testing.assert_array_equal(n.tile(scalar,d,'scalar',True),w)

    def test_all_assignments(self):
        for a,b,c,d in itertools.product(range(1,4),repeat=4):
            words=np.array([6]*a+[7]*b+[32770]*c+[32771]*d,'u2')
            groups=[(0,a,b),(a+b,c,d)]
            K=math.comb(a+b,a)*math.comb(c+d,c)
            all_cases=set()
            minuse=0
            counts=[0]*(min(a,b)+min(c,d)+1)
            for r in range(K):
                t,x=ch.assignments(groups,K,r)
                idx=[k for v in x for k in v]
                self.assertTrue(len(x)>=minuse)
                minuse=len(x)
                counts[len(x)]+=1
                self.assertEqual(ch.assignments(groups,K,bits=idx),(t,r))
                u=words.copy()
                u[idx]^=1
                self.assertTrue(np.array_equal(np.sort(u),words))
                all_cases.add(u.tobytes())
            self.assertEqual(len(all_cases),K)
            for i in range(len(counts)):
                self.assertEqual(grade.capacity([(a,b,1),(c,d,1)],i),sum(counts[:i+1]))
            with self.assertRaises(ch.Capacity):ch.assignments(groups,K+1,0)

    def test_cardinality_and_ties(self):
        for width in range(1,9):
            for k in [1,2**width-1,2**width]:
                for j in range(k):
                    t,x=ch.binary(width,k,j)
                    self.assertEqual(ch.binary(width,k,bits=x),(t,j))
        with self.assertRaises(ValueError):ch.binary(7,2,bits=[5])
        with self.assertRaises(ValueError):ch.assignments([(0,1,2)],2,bits=[0,2])
        with self.assertRaises(ValueError):ch.assignments([(0,2,3)],5,bits=[0,1])
        self.assertEqual(grade.capacity([(1,3,2),(2,2,1)],1),11)
        self.assertEqual(ch.plans([(0,1,3),(4,1,3),(8,2,2)],11)[1],1)
        self.assertEqual(ch.plans([(0,1,3),(4,1,3),(8,2,2)],12)[1],2)

    def test_many_digits(self):
        p=n.Stream()
        for k in (1,14,3,2**333+3,7,1):p.index(k-1,k)
        q=n.Stream(p.finish())
        for k in (1,14,3,2**333+3,7,1):self.assertEqual(q.index(0,k),k-1)
        self.assertEqual(q.finish(),p.finish())
        with self.assertRaises(ValueError):n.Stream(b'\xff').index(0,3)
        with self.assertRaises(ValueError):n.Stream(b'\xff').finish()
        # Larger than fixed-width arithmetic.
        g=[(2*i,1,1) for i in range(244)]
        k=1<<174
        t,v=ch.assignments(g,k,k-2)
        self.assertEqual(ch.assignments(g,k,bits=[j for p in v for j in p]),(t,k-2))
        self.assertLess(grade.capacity([(1,1,244)],t-1),k)
        self.assertGreaterEqual(grade.capacity([(1,1,244)],t),k)

    def test_all_inverse_branches(self):
        # +0 and -0 collide on adding positive zero. The two weights of each
        # other bin have a unique promoted origin even after a last-bit flip.
        rng=np.random.default_rng(17)
        q=np.full((8,100),0x3000,dtype='u2')
        q[:,:3]=np.array(list(itertools.product((0,32768),repeat=3)))
        d=np.zeros(q.shape)
        d[:,4::2]=2.**-13
        for m in ('phase','single','pairs','straight'):
            live=n.tile(q,d,m,False)
            self.assertEqual(len(set(x.tobytes() for x in live)),8)
            self.assertTrue(np.array_equal(n.tile(live,d,m,True),q))
            if m!='single':
                self.assertTrue(np.array_equal(np.sort(live,1),np.sort((q.view('f2')+d).astype('f2').view('u2'),1)))

    def test_fail_closed(self):
        q=np.full((65,210),0x3000,dtype='u2');q[-1,:]=32768
        a=np.ones((65,1))
        b=np.zeros((1,210))
        a.flags.writeable=b.flags.writeable=False
        root=n.sha(q)
        with self.assertRaises(ch.Capacity):n.move(q,(a,b),n.sha(a,b),'phase',root,'nobody')
        self.assertEqual(root,n.sha(q))
        q[-1]=0x3000
        q[-1,0]=0x3001
        start=n.sha(q)
        with self.assertRaises(ValueError):n.move(q,(a,b),n.sha(a,b),'phase',start,root)
        self.assertEqual(start,n.sha(q))
        with self.assertRaises(ValueError):n.move(q,(a,b),root,'phase',start,root)
        with self.assertRaises(ValueError):n.move(q,(a,b),n.sha(a,b),'phase',root,root)
        self.assertEqual(start,n.sha(q))

    def test_numerical(self):
        rng=np.random.default_rng(79)
        q=(rng.standard_normal((68,3072))*.01).astype('f4')
        w=((q.view('u4')>>16)<<16).view('f4').astype('f2').view('u2')
        a=rng.normal(0,.014,(68,4))
        b=rng.normal(0,.014,(4,3072))
        for v in (a,b):v.flags.writeable=False
        old=n.sha(w)
        result=audit(w,(a,b))
        self.assertGreater(result['stats']['aliases'],0)
        for c in result['certificates']:
            for key,group in (('restricted','eligible'),('unrestricted','all_bins')):
                grade.verify_min(c[group],c[key],c['K'],3072)
        for k in n.METHODS:
            v=result['arms'][k]
            payload,ins=n.move(w,(a,b),n.sha(a,b),k,old,v['sha'])
            _,back=n.move(w,(a,b),n.sha(a,b),k,v['sha'],old,True,payload)
            self.assertEqual(n.sha(w),old)
            self.assertEqual(back['sha'],old)
            self.assertEqual(payload is None,k!='external')
            self.assertEqual(ins['sha'],v['sha'])

if __name__=='__main__':unittest.main()
