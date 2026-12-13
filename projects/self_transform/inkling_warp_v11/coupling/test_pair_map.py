import io,unittest,sys,threading,hashlib
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import torch as t
import pair_map as p

def fixture():
    r,c=t.arange(p.H)[:,None],t.arange(p.W)[None,:]
    q=((17*r+31*c)%16601-8300).short()
    q[:,0]=16384
    scale=t.full((p.H,1),2.**-18)
    k=t.arange(p.H)
    head=t.stack([k%11-5,k%21-10]).float()
    view=q.float()*scale
    l=SimpleNamespace(_lock=threading.Lock(),active=set(),q={23:q},scale={23:scale},
                      m=SimpleNamespace(layers={23:{p.MAT:view},17:{p.MAT:t.zeros(1)}},
                                        d={'model.layers.23.'+p.MAT:view},head=head))
    l.roots=lambda:('12'*32,p.digest(p.raw(q),p.raw(scale)))
    return l

def bits():
    return (np.arange(1536)*31%7%4).astype('u1')

class PairTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):t.set_num_threads(2)
    def test_normalize(self):
        x=np.arange(65536,dtype='<u2')
        ok=np.isfinite(x.view('<f2'))
        actual=[p.units(int(a)) for a in x[ok]]
        np.testing.assert_array_equal(actual,x.view('<f2')[ok].astype('f8')*2**24)
        with self.assertRaises(ValueError):p.units(0x7c00)
        self.assertEqual([p.nearest_root(j,4) for j in range(-3,4)],[-2,-1,-1,0,1,1,2])
        vals=t.tensor([[1.]*2304,[0.]*2304])
        self.assertTrue((p.row_factor(vals)[0]==16).all())
    def test_coupled_edges(self):
        src=t.tensor([[4095,0,4096,4096,-4095,-1,-4096,-4096]],dtype=t.int16)
        u=t.tensor([4],dtype=t.int16)
        signs=t.tensor([[1,1],[1,-1],[-1,1],[-1,-1]],dtype=t.int32)
        new,n=p.section(src,u,signs,'coupling',0,False)
        self.assertEqual(n,4)
        self.assertEqual(new.tolist(),[[4099,-4,4092,4092,-4099,-5,-4092,-4100]])
        old,n=p.section(new.short(),u,signs,'coupling',0,True)
        self.assertTrue(t.equal(src,old))
        self.assertEqual(n,4)
        fx,ym,yp=p.directions('coupling',src,u,0,1)
        first=fx*u[:,None]*signs[:,0]
        second=t.where(signs[:,0]>0,yp,ym)*u[:,None]*signs[:,1]
        self.assertTrue(t.equal(t.stack((first,second),2).flatten(1),new-src.int()))
    def test_live_state(self):
        live=fixture()
        writer=p.Writer(live)
        q=live.q[23]
        heads=live.m.head
        u,_=p.row_factor(heads)
        roots=[]
        for name in p.NAMES:
            packet=writer.packet(name,bits())
            self.assertEqual(len(packet),448)
            with self.assertRaises(ValueError):writer.move(packet[:-1]+bytes([packet[-1]^1]))
            r=writer.move(packet)
            self.assertEqual(r['changed'],int(t.count_nonzero(u))*p.W)
            self.assertEqual(r['crossed']>0,name=='coupling')
            roots.append(r['codes'][1])
            with self.assertRaises(ValueError):writer.move(packet)
            with self.assertRaises(ValueError):writer.move(writer.packet(name,bits()^1),True)
            heads[1,0]+=1
            with self.assertRaises(ValueError):writer.move(packet,True)
            heads[1,0]-=1
            self.assertEqual(live.roots()[1],roots[-1])
            z=writer.move(packet,True)
            self.assertEqual(z['crossed'],r['crossed'])
            self.assertEqual(z['codes'],writer.base)
            self.assertEqual(z['compute'],writer.views)
        self.assertEqual(len(set(roots)),3)
        with self.assertRaises(ValueError):writer.packet('coupling',bits()|4)
    def test_overflow_late(self):
        live=fixture()
        u,_=p.row_factor(live.m.head)
        j=int(t.nonzero(u)[-1,0])
        live.q[23][j,-1]=32767 if u[j]>0 else -32768
        writer=p.Writer(live)
        packet=writer.packet('translation',np.full(1536,3))
        with self.assertRaises(OverflowError):writer.move(packet)
        self.assertEqual(live.roots(),writer.base)
        self.assertEqual(p.hashes(live),writer.views)
        self.assertIsNone(writer.current)
