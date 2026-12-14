"""Generated fixtures only. No checkpoint, model, requests or destination labels."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import torch as t

import alternatives as a
import comparisons as c
import timing
from actor import rows_hash
from turns import sha,states_of


class Additional(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(1)
        c.configure()
        self.rng=np.random.default_rng(516)
        self.ids=list(range(56))[::-1]
        q=self.rng.integers(102,106,(56,2304),dtype='<u2')
        w=self.rng.integers(256,size=q.shape,dtype='<u2')
        self.base=(q<<7)|(w&127)|((w&128)<<8)
        self.stamp=rows_hash(self.base,self.ids)
        self.s=states_of(self.base[self.ids])
        self.cmd=self.rng.integers(256,size=(56,288),dtype='u1')

    def test_codes(self):
        w=a.code4(*a.split(self.s),self.cmd)
        states,codes=a.inverse4(w)
        np.testing.assert_array_equal(self.s,states)
        np.testing.assert_array_equal(codes,self.cmd)
        self.assertEqual(len(set(self.cmd.ravel())),256)
        for name in ['four','e8']:
            u=self.cmd if name=='four' else self.cmd%241
            key=a.packet(self.stamp,self.ids,name,u)
            self.assertEqual(len(key),16192)
            values=a.plain_row(self.base[self.ids],u,name)
            active=sha(values)
            args=(self.base,self.ids,self.stamp,sha(key),name,active)
            with self.assertRaises(ValueError):
                a.action(*args,key[:-1])
            self.assertEqual(rows_hash(self.base,self.ids),self.stamp)
            a.action(*args,key)
            np.testing.assert_array_equal(self.base[self.ids],values)
            a.action(*args)
            self.assertEqual(rows_hash(self.base,self.ids),self.stamp)

    def test_solvers(self):
        h=t.from_numpy(self.rng.normal(size=(448,2304)).astype('f4'))
        y=t.arange(len(h))%56
        q=t.from_numpy(self.base).view(t.bfloat16).float()
        r=c.learn.regression(h,y,q,.3)
        with patch.object(c.learn,'STEPS',2):
            fac=c.aware(h,y,q,r,.001)
        wire=c.controls.encode_factors(self.stamp,*fac[:2],4)
        self.assertEqual(len(wire),15508)
        aa,bb=c.controls.factors(self.stamp,wire)
        self.assertTrue(t.equal(c.checked_quant(fac[0]),aa) and t.equal(c.checked_quant(fac[1],0),bb))
        for n in (0,1,4,8):
            packet=c.memory_fit(self.stamp,h,y,n)
            fn,_=c.nearest(self.stamp,packet)
            self.assertEqual(tuple(fn(h[:6]).shape),(6,56))

    @unittest.skipUnless(os.getenv('DIRECT_LIB'),'requires AVX512F+BW+DQ')
    def test_clocks(self):
        h=t.from_numpy(self.rng.normal(size=(64,2304)).astype('f4'))
        u=self.cmd%241
        v=a.pack_row(self.base[self.ids],u)
        e8=t.from_numpy(a.CENTERS[u].reshape(56,2304))
        for name in timing.FAMILIES:
            words=self.base.copy()
            ext=None
            if name=='native':
                matrix=t.from_numpy(self.base[self.ids]).view(t.bfloat16).float()
            else:
                if name=='inside':
                    words[self.ids]=v
                else:
                    ext=u
                matrix=e8
            answer=(h.double()@matrix.double().T).argmax(1).numpy()
            for width in (8,16):
                run=timing.runner(name,width,h,words,self.ids,ext)
                ns,got=run()
                self.assertGreater(ns,0)
                np.testing.assert_array_equal(got,answer)


if __name__=='__main__':
    unittest.main()
