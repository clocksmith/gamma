"""Independent graph tests with held-out position checks. Most need only tiny arrays."""
from __future__ import annotations
import torch as t,torch.nn.functional as F
import os,json,sys,unittest
from pathlib import Path
from target_loss import pass_vjp,trace,order
from functions_data import supports
from grade_functions import score
from incremental import direct,dense_conv
from stream12 import Shared
from corpus import STOP


class Unit(unittest.TestCase):
    def test_capped_vjp(self):
        seed=t.Generator().manual_seed(1021)
        for n,h,v,scale in [(2,7,73,2.),(17,34,1132,.25),(5,11,16,8.)]:
            x=(t.randn(n,h,generator=seed)*scale).requires_grad_()
            w=t.randn(v,h,generator=seed).bfloat16()
            tgt=t.randint(v,(n,),generator=seed)
            with t.enable_grad():
                ref=30*t.tanh((x@w.float().T)/30)
                other=F.cross_entropy(ref,tgt)
                (g,)=t.autograd.grad(other,x)
            y,hit,f=pass_vjp(x,w,tgt,13)
            self.assertLess(abs(float(y-other.detach())),2.e-5)
            self.assertEqual(hit,int((ref.argmax(1)==tgt).sum()))
            self.assertLess(float(t.linalg.vector_norm(f-g)/g.norm()),2.e-5)

    def test_judge(self):
        s='fn paddle(a,b) { if (a < b) { return b*a; } return 4+a; }'
        self.assertTrue(score('paddle',s,True)['success'])
        self.assertFalse(score('paddle',s.replace('<','<='),True)['success'])
        self.assertFalse(score('paddle',s,False)['success'])
        self.assertTrue(score('paddle','def paddle(a,b):\n    return a*b if a<b else 4+a',True)['semantic'])

    def test_inputs(self):
        from tokenizers import Tokenizer
        tk=Tokenizer.from_file(os.environ['GEN_TOKENIZER'])
        tr,d,info=supports(tk)
        self.assertEqual(info,json.loads(Path('functions.json').read_bytes()))
        self.assertEqual(len(set(q['case'] for q in tr)&set(d['base'])),0)
        for epoch in range(4):
            for group in order(tr,epoch,2 if epoch==0 else 1):
                self.assertEqual(len(group),2 if epoch==0 else 1)
                self.assertTrue(all(q['goal'][-1]==STOP for q in group))


@unittest.skipUnless(os.environ.get('ACTUAL_PATHS')=='1','needs staged path graph')
class Trace(unittest.TestCase):
    def test_kv(self):
        from run import Paths
        seqs=[[3,2,1,7,2,8],[3,2,1,7,3],[3,2,1,6,4,3,1]]
        p=Paths(seqs)
        g=t.Generator().manual_seed(321)
        c=Shared(p,seqs,3)
        n=len(p.ids)
        q=t.randn((n,24,128),generator=g)
        k,v=[t.randn((n,8,128),generator=g).repeat_interleave(3,1) for _ in range(2)]
        b=t.randn((n,24,16),generator=g)
        r=t.randn((16,16),generator=g)
        s=t.randn((n,24),generator=g)
        x=t.randn((n,1024),generator=g)
        w=t.randn((1024,1,4),generator=g)
        out=c.mix(q,k,v,b,r,s)
        y=c.conv(x,w)
        paths=c.paths
        for path in paths:
            truth=direct(q[path],k[path],v[path],b[path],r,s[path])
            self.assertTrue(t.allclose(out[path],truth,atol=7e-6))
            self.assertTrue(t.equal(y[path],dense_conv(x[path],w)))
        keep=[0,2]
        c.tree=None
        c.step(keep)
        data=[u[keep] for u in [q,k,v,b,r,s]]
        data[4]=r
        z=c.mix(*data)
        a=c.conv(x[keep],w)
        for slot,i in enumerate(keep):
            path=t.cat((paths[i],t.tensor([i])))
            truth=direct(q[path],k[path],v[path],b[path],r,s[path])
            self.assertTrue(t.allclose(z[slot],truth[-1],atol=7e-6))
            self.assertTrue(t.allclose(a[slot],dense_conv(x[path],w)[-1],atol=1e-6))

    def test_graphs(self):
        from run import tokenizer,Paths
        train,dev,info=supports(tokenizer)
        for k in range(4):
            for group in order(train,k,2 if k==0 else 1):
                p,y,n=trace(group)
                self.assertEqual(n,len(p.ends))
                self.assertEqual(y.tolist(),sum([s['goal'] for s in group],[]))
        for split in dev.values():
            x=list(split.values())
            t0=Paths(x)
            self.assertLessEqual(len(t0.ids),900)
            self.assertEqual(len(t0.ends),8)


if __name__=='__main__':unittest.main()
