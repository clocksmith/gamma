"""Small checks on a shared-site graph, disjoint from actual outcomes."""
import unittest,tempfile,io,json,sys,hashlib,types
from unittest.mock import patch
from pathlib import Path
import torch as t
import train as u
from batches import GROUPS,ARMS,SITES,WEIGHT,message
from precision import quantize
from collect import merge

class Test(unittest.TestCase):
    def setUp(self):
        self.cases=[dict(id=str(j),pair=j//2,gold='YES' if j%2 else 'NO',base=0.) for j in range(48)]
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name)
        self.trace=[]
        self.emit=lambda e,**kw:self.trace.append(dict(event=e,**kw))
        m=patch.multiple(u,WIDTH=12,HEIGHT=12)
        m.start();self.addCleanup(m.stop)
        t.manual_seed(53)
        self.m=types.SimpleNamespace(layers={i:{WEIGHT:t.randn(12,12)*.07} for i in SITES})
        def tiny(offset,n):
            key=t.randn(n,12)
            def margins(m,active):
                if m._resume is None:
                    h=key.tanh()
                    if m._save_prefix:m._capture=(key,(key,),(key,[key]),h)
                else:h=m._resume[-1]
                for i in (17,17,17,23):
                    x=h
                    z=h@m.layers[i][WEIGHT].T
                    if active:
                        a,b=active[0][i]
                        z=z+(h@a.T)@b.T
                    if m._taps is not None:
                        m._taps.append((i,x.detach(),z))
                        z.retain_grad()
                    h=h+.5*z.tanh()
                return h[:,0]-h[:,1]
            return (self.cases[offset:offset+n],types.SimpleNamespace(margins=margins,ids=range(n),total=2*n))
        self.fit=[tiny(0,14),tiny(14,34)]
    def test_full(self):
        before=u.weight_hash(self.m)
        with t.no_grad():
            params=u.plain(5140)
            prefixes,svd=u.prepare(self.m,self.fit,self.emit)
            self.assertEqual(self.trace[0]['max_margin'],0.)
            self.assertEqual(self.trace[0]['max_grad'],[0.,0.])
            self.assertEqual(len(prefixes),2)
            self.assertEqual(u.weight_hash(self.m),before)
            shas={}
            for arm,start in zip(ARMS,(svd,params)):
                fp=io.StringIO()
                sha=shas[arm]=u.fit_arm(self.m,self.fit,prefixes,GROUPS[0],arm,start,self.out,fp,self.emit)
                self.assertEqual(len([r for r in self.trace if r.get('arm')==arm and r['event']=='update']),25)
                fitted=list(map(json.loads,fp.getvalue().splitlines()))
                self.assertEqual(len(fitted),96)
                loaded=u.decode(self.out/(arm+'.f32'),sha)
                self.assertEqual([r['margin'] for r in fitted if r['step']==25],
                                 [m for _,p in self.fit for m in u.forward(self.m,p,loaded).tolist()])
                with self.assertRaises(RuntimeError):u.decode(self.out/(arm+'.f32'),'wrong')
            u.validate(self.m,GROUPS[0],self.fit,shas,self.out,self.emit)
            self.assertEqual(len((self.out/'results.jsonl').read_text().splitlines()),144)
            self.assertEqual(u.weight_hash(self.m),before)
    def test_svd(self):
        w=t.randn(12,12)
        g=t.randn_like(w)
        (a,b),stats=u.svd(w,g)
        self.assertAlmostEqual(float((b@a).norm()/w.norm()),.01,places=7)
        self.assertLess(stats['slope'],0)
        with self.assertRaises(ArithmeticError):u.svd(w,g*0)
    def test_global_loss(self):
        t.manual_seed(141)
        x=t.randn(48,requires_grad=True)
        sign=t.sign(t.randn_like(x))
        direct=t.autograd.grad(u.solver.loss(x,sign,48),x)[0]
        part=t.autograd.grad(u.solver.loss(x[:6],sign[:6],48)+u.solver.loss(x[6:],sign[6:],48),x)[0]
        # Vector and scalar softplus paths differ by one FP32 ulp on the Jupiter fixture.
        oracle=-sign.double()*t.sigmoid(-x.detach().double()*sign)/48
        for grad in (part,direct):
            t.testing.assert_close(grad.double(),oracle,rtol=4*t.finfo(x.dtype).eps,atol=0.)
    def test_q16(self):
        v=t.randn(6,8)
        q,s=quantize(v)
        self.assertEqual(q.dtype,t.int16)
        self.assertTrue((q.abs().amax(1)==16384).all())
        self.assertTrue(((q*s-v).abs()<=.501*s).all())
        with self.assertRaises(ValueError):quantize(v*0)
    def test_preserves_prompt(self):
        msg=message('Check it.','Example text')
        self.assertIn('Check it. Reply YES or NO.',msg)
        self.assertIn('Case: Example text\nAnswer:<|end_message|>',msg)
        self.assertNotIn('gold',msg)
    def test_rejects_wrong_group(self):
        with self.assertRaises(ValueError):u.go('solo-S3')
    def test_reference(self):
        g=GROUPS[0];d=self.out/g;d.mkdir()
        entries=[dict(id=str(i),group=g,arm=a,margin=1.) for i in range(32) for a in ('q16',*ARMS)]
        file=d/'results.jsonl'
        file.write_text(''.join(json.dumps(v)+'\n' for v in entries))
        (d/'fits.jsonl').touch()
        self.assertEqual(len(merge(g,self.out,entries)[1]),64)
        entries[0]['margin']=0.
        with self.assertRaises(AssertionError):merge(g,self.out,entries)
if __name__=='__main__':unittest.main()
