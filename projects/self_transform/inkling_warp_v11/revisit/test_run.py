"""Exercise the optimizer crossing and exact replay stop on tiny matrices, without a model."""
import sys,os,tempfile,unittest,types,io,json,importlib.util
from pathlib import Path
from unittest import mock
import torch as t

class TestRevisit(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        source=Path(__file__).resolve().parent
        spec=importlib.util.spec_from_file_location('trial',source/'fit.py')
        self.events=[]
        run=types.SimpleNamespace(initialize=None,emit=lambda e,**kw:self.events.append(dict(event=e,**kw)),
          train={},encode=None,Paths=None,sites=(11,17,23),t=t,data=None)
        self.trial=importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules,run=run):
            spec.loader.exec_module(self.trial)
        os.chdir(temp.name)
        u=self.trial
        u.WIDTH=u.HEIGHT=8
        u.OUT.mkdir()
        t.manual_seed(514)
        self.m=types.SimpleNamespace(layers={i:{u.WEIGHT:t.randn(8,8)*.1} for i in u.sites})
        x=t.randn(8,8)
        def margins(m,active):
            z=x
            for i in (11,17,11,17,11,17,23):
                h=z@m.layers[i][u.WEIGHT].T
                for params in active:
                    a,b=params[i]
                    h=h+(z@a.T)@b.T
                z=z+h.tanh()
            return z[:,0]
        self.p=types.SimpleNamespace(ids=list(range(8)),total=8,margins=margins)
        self.rows=[dict(pair=j//2,id=str(j),gold='YES' if j%2 else 'NO') for j in range(8)]
        self.y=t.tensor([1 if j%2 else -1 for j in range(8)])
    def test_arms(self):
        u=self.trial
        starts=[u.random_start(315),u.initial_svd(self.m,'a',self.p,self.y)]
        # A reference third step independent of the trial trainer.
        params={i:tuple(x.clone().requires_grad_() for x in v) for i,v in starts[0].items()}
        opt=t.optim.Adam([v for pair in params.values() for v in pair],lr=.0005,foreach=False)
        for j in range(3):
            opt.zero_grad(set_to_none=True)
            t.nn.functional.softplus(-self.y*self.p.margins(self.m,[params])).mean().backward()
            opt.step()
        Path('a.f32').write_bytes(u.raw(params))
        for j,arm in enumerate(u.ARMS):
            with self.subTest(arm=arm),t.no_grad():
                out=io.StringIO()
                h=u.fit(self.m,'a',self.p,self.y,self.rows,arm,starts[j//2],out)
                logs=[json.loads(line) for line in out.getvalue().splitlines()]
                self.assertEqual(len(logs),24)
                self.assertEqual({r['step'] for r in logs},{0,3,25})
                self.assertEqual(len([r for r in self.events if r['event']=='update' and r['arm']==arm]),25)
                loaded=u.load('a',arm,{'a':{arm:h}})
                self.assertEqual(self.p.margins(self.m,[loaded]).tolist(),[r['margin'] for r in logs if r['step']==25])
                with self.assertRaises(AssertionError):
                    u.load('a',arm,{'a':{arm:'undeclared'}})
    def test_reject_reference_mismatch(self):
        u=self.trial
        Path('a.f32').write_bytes(b'bad')
        with self.assertRaisesRegex(RuntimeError,'differs'), t.no_grad():
            u.fit(self.m,'a',self.p,self.y,self.rows,'continued',u.random_start(315),io.StringIO())
        self.assertFalse(list(u.OUT.iterdir()))

if __name__=='__main__':unittest.main()
