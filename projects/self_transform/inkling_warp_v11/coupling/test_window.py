"""Check overlapping windows and two causal convolutions, including the shared-node gradient."""
from types import SimpleNamespace
import unittest
import torch as t
from pair_map import MAT
import window as w

def mix(xs,q):
    y=t.stack(xs,1)
    return (t.bmm((y@q).softmax(1).transpose(1,2),y).squeeze(1),)

def path(prev):
    indices=t.arange(len(prev))
    table=[]
    for i in range(4):
        table.append((indices.clamp(min=0),(indices>=0).double()[:,None]))
        indices=t.tensor(prev+[-1])[indices]
    def conv(x,v):
        y=x
        for i,(origin,mask) in enumerate(table):
            y=y+x.index_select(0,origin)*(v[:,0,3-i]*mask)
        return y/5**.5
    return SimpleNamespace(prev=table,conv=conv)

class Windows(unittest.TestCase):
    def setUp(self):
        t.manual_seed(707)
        t.set_num_threads(1)
        def draw(*x):return t.randn(*x,dtype=t.float64)*.4
        prev=list(range(-1,10))+[6,11,12,10,14,15]
        p=path(prev)
        p.ends=[10,13,16]
        h,k=17,9
        mat=draw(h,k)
        v={MAT:mat,'post_attention_convolution.conv1d.weight':draw(h,1,4),
           'post_mlp_convolution.conv1d.weight':draw(h,1,4),'post_attention_layernorm.weight':draw(h),
           'mlp_input.query':draw(h,1)}
        self.m=SimpleNamespace(layers={23:v},head=draw(2,h),moe=lambda a,*args:t.sin(a*1.5),
                               d={'model.final_input.query':draw(h,1),'model.norm.weight':draw(h)})
        self.api=SimpleNamespace(mix=mix,rms=lambda x:x*t.rsqrt(x.square().mean(-1,keepdim=True)+1e-6))
        self.full=w.Full(p,draw(len(prev),k),draw(len(prev),h),tuple(draw(len(prev),h) for _ in range(3)))
    def test_shared_window(self):
        full=self.full
        ab=(t.randn(4,9,dtype=t.float64),t.randn(17,4,dtype=t.float64))
        p=self.m.layers[23][MAT]
        p.requires_grad_(True)
        for arm in (None,ab):
            with t.enable_grad():
                scores=full.scores(self.api,self.m,arm)
                last=full.subset()
                other,g=last.scores(self.api,self.m,arm,vjp=True)
                t.testing.assert_close(scores,other,atol=1e-12,rtol=1e-12)
                self.assertTrue(t.equal(last.key[0,4],last.key[1,3]))
                for j in range(len(scores)):
                    grad=t.autograd.grad(scores[j],p,retain_graph=True)[0]
                    t.testing.assert_close(grad,g[j].T@last.key[j],atol=1e-12,rtol=1e-12)
                y=t.tensor([1,-1,-1])
                grad=t.autograd.grad(.5*((scores-2*y)**2).mean(),p)[0]
                rel=w.check_gradient(grad,other,g,last.key,y)
                self.assertLess(rel,1e-12)
                with self.assertRaises(ValueError):w.check_gradient(grad,other,g*1.01,last.key,y)
    def test_prefix_cut(self):
        with t.no_grad():
            before=self.full.scores(self.api,self.m)
            self.full.key[0]*=1000
            self.assertTrue(t.equal(before,self.full.scores(self.api,self.m)))
            self.full.key[4]*=1000
            self.assertFalse(t.equal(before,self.full.scores(self.api,self.m)))
            self.full.paths.ends=[5]
            with self.assertRaises(ValueError):self.full.subset()
    def test_crossing(self):
        with self.assertRaises(ValueError):w.compare(t.tensor([-1e-6]),t.tensor([1e-6]))
        last=self.full.subset()
        copies=w.join([last,last])
        t.testing.assert_close(copies.scores(self.api,self.m),last.scores(self.api,self.m).repeat(2))
