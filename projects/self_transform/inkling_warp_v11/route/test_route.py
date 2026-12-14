"""Synthetic data only. Check each block update against the literal loss and test exact in-place switching."""
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path

import numpy as np
import torch as t

from foldcode import K,D,LOCAL,STEP,fold,encode,digest
from live import Live
from finite_fit import solve,condition,block_fit,sweep,loss,nearest,BOOK
from deploy import fitting,runtime,shifted


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t.set_num_threads(1)
        t.set_grad_enabled(False)
        rng=np.random.default_rng(18)
        cls.h=rng.normal(0.,.1,(512,D))+rng.normal(0.,.45,(1,D))
        cls.y=rng.permutation(np.arange(512)%K)
        cls.h+=rng.normal(0.,.04,(K,D))[cls.y]
        cls.w=rng.integers(14700,16200,(K,D),dtype=np.uint16)
        cls.w|=rng.integers(0,2,(K,D),dtype=np.uint16)<<15
        cls.z=fold(cls.w)
        cls.root=digest(cls.w)
        cls.code=rng.integers(0,len(BOOK),size=(K,D//8),dtype=np.uint8)

    def test_nearest(self):
        rng=np.random.default_rng(64)
        a,b=rng.normal(size=(2,K,8))
        m=rng.normal(size=(8,8))
        chosen=nearest(a,m@m.T,b)
        for r in range(K):
            d=np.square((a[r]-b[r]-BOOK)@m).sum(1)
            self.assertEqual(d.argmin(),chosen[r])

    def test_exact_loss(self):
        data=condition(self.h,self.y,.3)
        x,y,v,h,u,p=data
        self.assertTrue(np.allclose(h[:3]@u.T@u,np.eye(D)[:3],atol=1.e-8))
        z=self.z/STEP
        c=block_fit(v,z,u)
        a=loss(z+BOOK[c].reshape(K,D),x,y,p)
        sweep(c,z,data,False)
        w=z+BOOK[c].reshape(K,D)
        b=loss(w,x,y,p)
        self.assertLessEqual(b,a)
        # The final block update for each of three rows should minimize its own loss.
        for r in (3,26,60):
            target=y[:,r]-x[:,:-8]@w[r,:-8]
            alts=BOOK+z[r,-8:]
            cost=np.square(target[:,None]-x[:,-8:]@alts.T).sum(0)+p*np.square(alts).sum(1)
            self.assertEqual(cost.argmin(),c[r,-1])

    def test_refuse(self):
        w=self.w.copy()
        bad=self.z.copy()
        bad[-1,-1]=-17000
        with self.assertRaises(ValueError):
            solve(self.h,self.y,bad,.3)
        p=encode(self.root,self.code)
        q=encode(self.root,self.code[:,::-1])
        live=Live(w,self.root,{'fit':p,'uncorrected':q},LOCAL)
        self.assertEqual(live.negative(),self.root)
        live.move('fit')
        after=digest(w)
        # A different valid payload cannot take the place of the active one.
        live.packets['fit']=q
        with self.assertRaises((ValueError,OverflowError)):
            live.move('base')
        self.assertEqual(digest(w),after)

    def test_stack(self):
        w=self.w.copy()
        p=encode(self.root,self.code)
        q=encode(self.root,(self.code+np.uint8(1))%len(BOOK))
        live=Live(w,self.root,{'fit':p,'uncorrected':q},LOCAL)
        live.move('fit')
        direct=live.move('uncorrected')['sha']
        live.move('base')
        self.assertEqual(live.move('uncorrected')['sha'],direct)
        live.move('base')
        self.assertEqual(len(live.hundred()),100)
        self.assertEqual(digest(w),self.root)

    def test_selection_and_deployment(self):
        t.manual_seed(837)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            head=t.from_numpy(self.w.copy()).view(t.bfloat16)
            data=(t.tensor(self.h).float(),t.tensor(self.y).long())
            self.assertTrue(np.array_equal(shifted(head,LOCAL),self.z))
            emit=lambda tag,**kwargs:None
            record=fitting(head,self.root,data,*[r[:256] for r in data],out,emit,LOCAL)
            payloads={name:(out/(name+'.bin')).read_bytes() for name in record}
            with patch("bench.loaded",return_value=[{"gold":"NO"}]*16):
                live,pred,stats,old=runtime(head,self.root,payloads,data[0],data[0][:16],emit,LOCAL)
            self.assertEqual(live.active,'base')
            self.assertEqual(set(pred),{'fit','uncorrected','external'})
            self.assertEqual(len(live.hundred()),100)
            self.assertEqual(digest(live.words),self.root)


if __name__=='__main__':
    unittest.main()
