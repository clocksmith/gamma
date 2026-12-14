"""Independent single-word check, failure atomicity and full-size refit on synthetic factors."""
import itertools,math,unittest
import torch as t
import numpy as np
import fit_budget as ft
import budget_map as bm
from run_budget import svd,sha,evaluate
from report_budget import ALL

def nearest(n,d):
    factor=-1 if n<0 else 1
    whole,rem=divmod(abs(n),d)
    return factor*(whole+int(rem*2>=d))

def forward(x,y,j,dx,dy):
    def a(z):return nearest(z*j,64)
    def b(z):return nearest(128*j*z,4096+j*j)
    x-=a(y)
    y+=b(x)
    x-=a(y)
    x+=dx
    y+=dy
    x+=a(y)
    y-=b(x)
    x+=a(y)
    return x,y

class Check(unittest.TestCase):
    def test_dp(self):
        rng=np.random.default_rng(2304)
        for _ in range(16):
            gains=rng.integers(-9,11,(5,3)).tolist()
            real,rates=ft.allocate(gains,8)
            self.assertEqual(real,max(sum(([0]+g)[b] for b,g in zip(r,gains)) for r in
                  itertools.product(range(4),repeat=5) if sum(r)<=8))

    def test_steps(self):
        rng=np.random.default_rng(3117)
        q=rng.integers(-16384,16385,size=(8,3072),dtype=np.int16)
        s=np.ones((8,1))
        d=rng.integers(-200,201,size=q.shape)*.5
        angles=np.resize(ft.ANGLES,24)
        out=bm.step(q,d,s,angles,True,1)
        self.assertTrue(np.array_equal(q,bm.step(out,-d,s,angles,True,1)))
        check=np.empty_like(out)
        for r,row in enumerate(q):
            for j in range(0,3072,2):
                dx,dy=[nearest(int(2*x),2) for x in d[r,j:j+2]]
                check[r,j:j+2]=forward(int(row[j]),int(row[j+1]),int(angles[j//128]),dx,dy)
        self.assertTrue(np.array_equal(check,out))
        self.assertTrue(np.allclose(d,ft.rotate(ft.rotate(d,angles),-angles),atol=1.e-11,rtol=0.))
        self.assertGreater(np.count_nonzero(out-bm.step(q,ft.rotate(d,-angles),s,angles,False,1)),0)

    def test_codec(self):
        rng=np.random.default_rng(41)
        root='ab'*32
        rate=0
        choices=[]
        groups=[]
        for k in range(1,7):
            for a in ft.roster('phase',k):
                if rate+k>32:
                    groups.append(choices)
                    rate,choices=0,[]
                tab=ft.table(k,a)
                def value(n):
                    ids=rng.integers(0,len(tab),n//tab.shape[1],dtype='u1')
                    return ft.Code(k,a,.5,ids)
                choices.append((value(2304),value(3072)))
                rate+=k
        groups.append(choices)
        for group in groups:
            p=bm.encode(11,root,group,np.resize(ft.ANGLES,24),True)
            a,b,angles,live=bm.decode(p,11,root)
            self.assertTrue(live)
            for v,w in zip((a,b),ft.factors(group)):
                self.assertTrue(np.array_equal(v,w))
            for index in (0,12,32,224,-1):
                broken=bytearray(p)
                broken[index]^=1
                with self.assertRaises(ValueError):bm.decode(bytes(broken),11,root)
            with self.assertRaises(ValueError):bm.decode(p,17,root)
            with self.assertRaises(ValueError):bm.decode(p,11,'ab'*31+'aa')
            with self.assertRaises(ValueError):bm.decode(bm.seal(p[:200]+bytes([127])+p[201:-32],root),11,root)

    def test_overflow(self):
        q=np.zeros((2304,3072),dtype='<i2')
        q[-1,-1]=32767
        s=np.ones((2304,1),dtype='<f4')
        root=bm.digest(q,s).hex()
        unity=lambda n:ft.Code(1,0,1.,np.ones(n,dtype='u1'))
        p=bm.encode(17,root,[(unity(2304),unity(3072))],np.zeros(24),True)
        with self.assertRaisesRegex(ValueError,'overflow'):bm.transition(q,s,17,root,root,p,1)
        self.assertEqual(bm.digest(q,s).hex(),root)

    def test_full(self):
        t.set_num_threads(1)
        rng=t.Generator().manual_seed(4531)
        q=t.randint(-16384,16385,(2304,3072),dtype=t.int16,generator=rng)
        s=t.full((2304,1),1.e-6)
        a=t.randn(16,3072,dtype=t.float64,generator=rng)*.005
        b=t.randn(2304,16,dtype=t.float64,generator=rng)*.005
        ss=float((b@a).square().sum())
        r=dict(site=11,initial=sha(q,s),ss=ss,arms={},floor=0)
        evaluate(r,q,s,b@a,svd(a,b,1.)[:2])
        self.assertEqual(set(r['arms']),set(ALL))
        for x in r['arms'].values():self.assertEqual(x['undo']['sha'],r['initial'])
        self.assertNotEqual(r['arms']['phase_turn']['apply']['sha'],r['arms']['phase_turn_live']['apply']['sha'])

if __name__=='__main__':unittest.main()
