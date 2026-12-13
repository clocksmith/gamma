"""Synthetic program arithmetic, independent dense oracle and a second-site failure."""
from unittest import TestCase
from unittest.mock import patch
from contextlib import ExitStack
from types import SimpleNamespace
import torch as t
import struct,hashlib,sys,threading
import lattice as L
from lattice import SITES,WEIGHT

def explicit(site,n):
    p,q,r,c,freq=L.design(site)
    def h(k,i):return (-1)**((int(k)&int(i)).bit_count())
    u=t.tensor([[h(k,i) for k in freq[:n]] for i in p],dtype=t.float64)
    v=t.tensor([[h(k,i) for k in freq[:n]] for i in q],dtype=t.float64)
    return r.double()[:,None]*u,c.double()[:,None]*v

class Arithmetic(TestCase):
    def setUp(self):
        t.manual_seed(8124)
        ctx=ExitStack()
        self.addCleanup(ctx.close)
        L.design.cache_clear()
        self.addCleanup(L.design.cache_clear)
        ctx.enter_context(patch.multiple(L,H=13,W=15,N=512,PART=4))
        self.m=SimpleNamespace(layers={s:{WEIGHT:t.randn(L.H,L.W)} for s in SITES})
        self.m.d={f'model.layers.{s}.'+WEIGHT:self.m.layers[s][WEIGHT] for s in SITES}
        roots=[]
        for s in SITES:
            f=self.m.layers[s][WEIGHT].half().float()
            v=f.abs().amax(1,keepdim=True)/16384
            roots.append(L.sha((f/v+.5).floor().short(),v))
        ctx.enter_context(patch.object(L,'Q16',tuple(roots)))
        self.state=L.State(self.m)
        self.params={s:(t.randn(4,L.W)*.1,t.randn(L.H,4)*.1) for s in SITES}
    def packet(self,size):
        return L.walsh_packet({s:1.5*t.randn(L.coefficients(size),dtype=t.float64) for s in SITES},size)
    def test_adjoint_and_rounding(self):
        for s in SITES:
            for size in L.SIZES:
                n=L.coefficients(size)
                u,v=explicit(s,n)
                q=t.randint(-2047,2047,(n,),dtype=t.int16)
                d=(u*q.double())@v.T
                self.assertTrue(t.equal(L.Walsh(s,q).section(0,L.H),d.sign()*((d.abs()+32)/64).floor()))
                g=t.randn(L.H,L.W)
                scale=self.state.scale[s]
                want=(u.T@(g.double()*scale)@v).diag()
                t.testing.assert_close(L.pullback(s,g,scale,n),want,rtol=1e-11,atol=1e-14)
    def test_involution(self):
        x=t.randint(-4096,4096,(L.N,))
        self.assertTrue(t.equal(L.fwht(L.fwht(x)),x*L.N))
        with self.assertRaises(ValueError):L.fwht(x[:133])
    def test_sizes(self):
        for size in L.SIZES:
            data=self.packet(size)
            self.assertEqual(len(data),size)
            self.assertEqual(data[:4],b'WH01')
            self.assertEqual(L.sha(data),hashlib.sha256(data).hexdigest())
            self.assertEqual(len(L.decode(data)),2)
    def test_rank_quantization(self):
        p=L.rank_packet(self.params,self.state.scale)
        self.assertEqual(len(p),64+2*4*(L.H+L.W+4))
        rank=L.decode(p)
        for s in SITES:
            a,b=self.params[s]
            u=b.double()/self.state.scale[s]
            expected=t.zeros_like(self.state.q[s])
            for i in range(L.H):
                for j in range(L.W):
                    accum=0
                    for k in range(4):
                        left=max(map(abs,u[:,k].tolist()))/127
                        right=max(map(abs,a[k].tolist()))/127
                        def nearest(f):return (1 if f>=0 else -1)*int(abs(f)+.5)
                        accum+=nearest(float(u[i,k])/left)*nearest(float(a[k,j])/right)*nearest(left*right*2**22)
                    expected[i,j]=nearest(accum/2**22)
            self.assertTrue(t.equal(rank[s].section(0,L.H),expected))
    def test_ties(self):
        self.assertEqual(L.fixed(t.tensor([-7,-6,-5,-2,0,1,2,6]),2).tolist(),[-2,-2,-1,-1,0,0,1,2])
    def test_checked_commuting_sum(self):
        state=self.state
        a,b,c=self.packet(512),self.packet(1024),L.rank_packet(self.params,state.scale)
        base=state.roots()
        expected={}
        for order in [(a,b,c),(c,b,a)]:
            for i,p in enumerate(order):
                state.change(add=p)
                key=frozenset(order[:i+1])
                self.assertNotEqual(base,state.roots())
                self.assertEqual(expected.setdefault(key,state.roots()),state.roots())
                for site in SITES:
                    self.assertTrue(t.equal(state.q[site]*state.scale[site],state.m.layers[site][WEIGHT]))
            for i,p in enumerate(order):
                state.change(remove=p)
                self.assertEqual(expected.setdefault(frozenset(order[i+1:]),state.roots()),state.roots())
            self.assertEqual(base,state.roots())
            self.assertFalse(state.active)
    def test_replace(self):
        a,b=self.packet(512),self.packet(2048)
        state=self.state
        state.change(add=a)
        one=state.roots()
        state.change(remove=a,add=b)
        two=state.roots()
        state.change(remove=b,add=a)
        self.assertEqual(one,state.roots())
        state.change(remove=a)
        state.change(add=b)
        self.assertEqual(two,state.roots())
    def test_no_write(self):
        packet=self.packet(512)
        s=23
        delta=L.decode(packet)[s].section(L.H-1,L.H)
        idx=delta.abs().argmax()
        self.assertTrue(delta.abs().max()>0)
        target=self.state.q[s][-1]
        target[idx]=32767 if delta[0,idx]>0 else -32768
        saved=self.state.roots()
        live=[L.sha(self.m.layers[i][WEIGHT]) for i in SITES]
        with self.assertRaises(OverflowError):self.state.change(add=packet)
        self.assertEqual(saved,self.state.roots())
        self.assertEqual(live,[L.sha(self.m.layers[i][WEIGHT]) for i in SITES])
        self.assertFalse(self.state.active)
    def test_model_dict(self):
        for s in SITES:
            self.assertIs(self.m.d[f'model.layers.{s}.'+WEIGHT], self.m.layers[s][WEIGHT])
        self.m.d['model.layers.17.'+WEIGHT]=self.m.layers[17][WEIGHT].clone()
        with self.assertRaises(ValueError):L.State(self.m)
    def test_reject_bad_inputs(self):
        old=self.state.roots()
        packet=self.packet(512)
        for bad in [bytearray(packet),packet+b'\x00',packet[:30],packet[:-1]+bytes([packet[-1]^4]),
                    L.seal(b'WH01',7,112,L.SEED,packet[32:-32]),
                    L.seal(b'XX01',6,112,L.SEED,packet[32:-32])]:
            with self.assertRaises(ValueError):self.state.change(add=bad)
        with self.assertRaises(ValueError):self.state.change(remove=packet)
        self.assertEqual(old,self.state.roots())
        self.state.change(add=packet)
        h=self.state.roots()
        with self.assertRaises(ValueError):self.state.change(add=packet)
        self.assertEqual(h,self.state.roots())
    def test_zeros(self):
        x={s:(a*0,b*0) for s,(a,b) in self.params.items()}
        p=L.rank_packet(x,self.state.scale)
        self.state.change(add=p)
        self.assertEqual(self.state.roots(),L.Q16)
    def test_reject_bad_factors(self):
        a,b=self.params[17]
        a[0,0]=float('nan')
        with self.assertRaises(ValueError):L.rank_packet(self.params,self.state.scale)
        for v in [512.,float('inf'),float('nan')]:
            with self.assertRaises(ValueError):L.walsh_packet({s:t.full((112,),v) for s in SITES},512)
