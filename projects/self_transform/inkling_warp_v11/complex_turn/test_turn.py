"""Check the exact deployment and its simulated twin on generated data."""
import unittest
from pathlib import Path
from types import SimpleNamespace
import torch as t
from turn_session import KEYS,change,Reading
import complex_map as cx
import train_functions as fit
import peft_grid as pg
from turn_score import gold,stats,read

class Check(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(2)
        t.manual_seed(10233)
        t.set_grad_enabled(False)
        m=SimpleNamespace(d={},layers=[{} for _ in range(24)])
        shape=(104,256)
        for i,k in KEYS:m.d[f'model.layers.{i}.'+k]=m.layers[i][k]=t.rand(*shape)*.1-.05
        self.st=pg.Lattice(m,{k:shape for k in KEYS})
        self.roots={k:cx.sha(self.st.q[k],self.st.scale[k]) for k in KEYS}
        self.coefs={}
        self.packets={}
        for k in KEYS:
            u=t.randn(104,8,dtype=t.float64)*.01
            v=t.randn(8,256,dtype=t.float64)*.01
            c=fit.initial('radial',u,v,t.tensor([.0002,.04]))
            c.fn.fill_(.10)
            self.coefs[k]=c
            self.packets[k]=cx.encode('radial',k[0],self.roots[k],c)
    def test_mechanics(self):
        st=self.st
        x=t.randn(17,256)
        readout=Reading(st)
        raw=[readout.read(x,*k) for k in KEYS]
        installed=change(st,self.packets,self.roots,st.initial,False)
        out=[readout.read(x,*k) for k in KEYS]
        undone=change(st,self.packets,self.roots,installed['state'],True)
        self.assertEqual(undone['state'],st.initial)
        readout.simulated={k:cx.decode(self.packets[k],k[0],self.roots[k],tuple(st.q[k].shape)) for k in KEYS}
        for k,r,y in zip(KEYS,raw,out,strict=True):
            self.assertFalse(t.equal(y,r))
            self.assertTrue(t.equal(y,readout.read(x,*k)))
        self.assertEqual(st.snapshot()[0],st.initial)
    def test_rejection(self):
        st=self.st
        k=KEYS[1]
        self.coefs[k].scales*=1000
        self.packets[k]=cx.encode('radial',k[0],self.roots[k],self.coefs[k])
        with self.assertRaises(ValueError):change(st,self.packets,self.roots,st.initial,False)
        self.assertEqual(st.snapshot()[0],st.initial)
    def test_policy(self):
        items=read(Path('turns.json'))['items']
        y=gold(items)
        fake=list(y)
        fake[2]=y[1]
        fake[4]=y[4][:2]+[198]
        r=stats(fake,y,y,[z[0] for z in items])
        self.assertEqual((r['exact'],r['content'],r['tp'],r['fn'],r['fp'],r['tn']),(14,15,3,1,0,12))

if __name__=='__main__':unittest.main()
