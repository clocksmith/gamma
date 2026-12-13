"""Use a tiny recurrent fixture and real factor widths, no live model or actual scores."""
import os,sys,io,types,tempfile,json,importlib
from pathlib import Path
import unittest
from unittest import mock
import torch as t

class TestTrain(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        self.prior=t.get_num_threads()
        self.addCleanup(t.set_num_threads,self.prior)
        t.set_num_threads(1)
        self.events=[]
        run=types.SimpleNamespace(initialize=None,emit=lambda e,**kw:self.events.append(dict(event=e,**kw)),
            train={},encode=None,Paths=None,sites=(11,17,23),t=t,data=None)
        with mock.patch.dict(sys.modules,run=run):
            self.u=importlib.import_module('train_offset')
        os.chdir(temp.name)
        self.u.OUT.mkdir()
        t.manual_seed(537)
        self.x=t.randn(8,3072)
        def margins(m,active):
            x=self.x
            for i in (11,17,11,17,11,17,23):
                a,b=active[0][i]
                h=(x@a.T)@b.T
                x=x+t.nn.functional.pad(h.tanh(),(0,768))
            return x[:,0]
        self.p=types.SimpleNamespace(ids=list(range(8)),total=8,margins=margins)
        self.rows=[dict(pair=j//2,id=str(j),gold='YES' if j%2 else 'NO') for j in range(8)]
        self.m=types.SimpleNamespace(active=[])
        self.params=self.u.original.random_start(314)
        self.gate=dict(sha=self.u.original.checksum(self.u.original.raw(self.params)),
                       scores={str(j):float(v) for j,v in enumerate(self.x[:,0])})
    def test_fits(self):
        u=self.u
        endpoints=set()
        for arm in u.ARMS:
            fp=io.StringIO()
            sha=u.fit(self.m,'mock',self.p,self.rows,arm,self.params,self.gate,fp)
            logs=[json.loads(x) for x in fp.getvalue().splitlines()]
            self.assertEqual(len(logs),24)
            states=[r for r in self.events if r['arm']==arm and r['event']=='update']
            self.assertEqual(len(states),25)
            self.assertTrue(all(r['total_grad']<=.000001 for r in states))
            params=u.original.load('mock',arm,{'mock':{arm:sha}})
            self.assertEqual([r['margin'] for r in logs if r['step']==25],self.p.margins(self.m,[params]).tolist())
            endpoints.add(sha)
        self.assertEqual(len(endpoints),2)
    def test_guard(self):
        for key,value in [('sha','other'),('scores',dict(self.gate['scores'],bad=True))]:
            with self.assertRaisesRegex(RuntimeError,'different'):
                self.u.fit(self.m,'mock',self.p,self.rows,'paired',self.params,{**self.gate,key:value},io.StringIO())
        self.assertFalse(list(self.u.OUT.iterdir()))

if __name__=='__main__':unittest.main()
