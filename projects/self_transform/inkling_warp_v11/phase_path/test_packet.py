"""Native-sized fixtures without public factors or model input."""
import unittest
import numpy as np
import fit_budget as ft
import budget_map as bm
from pt_code import load_table
from pt_train import initial,pack
from pt_packet import seal,encode,unpack,move
from pt_fit import ContextCode,optimize
from pt_public import check_readback

class Packet(unittest.TestCase):
    def setUp(self):
        self.site=17
        self.rng=np.random.default_rng(2137)
        self.mode='phase'
        self.body=pack(self.mode,*initial(self.mode))
        self.book=load_table(self.body,self.mode)
        self.grid=np.zeros((2304,3072),dtype=np.int16)
        self.step=np.full((2304,1),2**-12,dtype=np.float32)
        self.root=bm.digest(self.grid,self.step).hex()
        def make(n):return ContextCode(2,.125,self.rng.integers(16,size=n//2,dtype='u1'),self.book)
        self.parts=[(make(2304),make(3072))]
        self.angles=np.zeros(24,dtype='i1')
        self.packet=encode(self.site,self.root,self.mode,self.body,self.parts,self.angles)
    def check(self,packet):
        with self.assertRaises(ValueError):
            move(self.grid,self.step,self.site,self.root,self.root,packet,self.mode,self.body,1)
        self.assertEqual(self.root,bm.digest(self.grid,self.step).hex())
    def test_bad(self):
        self.check(self.packet[:500])
        self.check(self.packet[1:]+b'x')
        for offset,byte in ((6,0),(7,2),(32,7),(33,0),(200,9),(21000,1),(4,18)):
            raw=bytearray(self.packet[:-32])
            raw[offset]=byte
            self.check(seal(bytes(raw),self.root,self.body))
        with self.assertRaises(ValueError):
            unpack(self.packet,self.site,self.root,self.mode,self.body[:-1]+b'x')
    def test_overflow(self):
        # Force a late overflow. No earlier entry may be written on that failure.
        self.step[-1]=2**-28
        self.root=bm.digest(self.grid,self.step).hex()
        self.check(encode(self.site,self.root,self.mode,self.body,self.parts,self.angles))
    def test_restore(self):
        check_readback(self.packet,self.mode,self.body,self.site,self.root,self.parts,self.angles)
        x=move(self.grid,self.step,self.site,self.root,self.root,self.packet,self.mode,self.body,1)
        self.assertNotEqual(x['sha'],self.root)
        z=move(self.grid,self.step,self.site,self.root,x['sha'],self.packet,self.mode,self.body,-1)
        self.assertEqual(z['sha'],self.root)
    def test_end_to_end(self):
        # Test the full allocator plus the same three projections' width. No model weights.
        u=self.rng.normal(size=(2304,11))*.005
        v=self.rng.normal(size=(11,3072))*.005
        opts=ft.prepare(u,v)
        terms,ang,trace=optimize(u,v,opts,self.book)
        self.assertEqual(len(trace['sse']),6)
        wire=encode(self.site,self.root,self.mode,self.body,terms,ang)
        check_readback(wire,self.mode,self.body,self.site,self.root,terms,ang)
        a,b=unpack(wire,self.site,self.root,self.mode,self.body)
        direct=np.square(u@v-a@b).sum()
        self.assertAlmostEqual(float(direct),trace['sse'][-1],places=11)
        self.assertEqual(len(wire),21760)
        self.assertLessEqual(sum(trace['rates']),32)
if __name__=='__main__':unittest.main()
