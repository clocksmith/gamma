import math,unittest
from unittest.mock import patch
import torch as t
import joint,train,test_q17

class Test(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(2)
        t.manual_seed(219)
    def test_graph(self):
        with patch.object(test_q17.G,'install',joint.install):
            m,p=test_q17.fixture()
        for i,k in joint.WEIGHTS:
            m.layers[i][k].requires_grad_(True)
        a=t.randn(4,2304)*.02
        b=t.randn(3072,4)*.01
        m.recorder=joint.Recorder(p.ends,{'active':(a,b),'no':(a,b*0.)})
        z=train.forward(m,p,taps=True,capture=True)
        self.assertEqual(len(m.recorder.calls),3)
        for pair in m.recorder.calls:
            self.assertEqual(max(pair['no']['tv']),0)
            self.assertGreater(max(pair['active']['tv']),0)
        m.recorder=None
        saved=m._capture
        self.assertEqual([x[0] for x in m._taps],list(joint.SLOTS[:2])*3+[joint.SLOTS[2]])
        z.sum().backward()
        for name,(i,k) in zip(joint.SLOTS,joint.WEIGHTS,strict=True):
            g=sum(y.grad.T@x for key,x,y in m._taps if key==name)
            t.testing.assert_close(g,m.layers[i][k].grad,rtol=2.e-4,atol=1.e-5)
        self.assertTrue(t.equal(train.forward(m,p,prefix=saved),z))
        _,fit=joint.prepare_and_fit()
        used={key:(t.randn(rank,width),t.randn(height,rank)) for rank,key,height,width in
              zip(joint.SPLIT,joint.SLOTS,(3072,2304,2304),(2304,3072,3072),strict=True)}
        data=fit.__globals__['packed'](used)
        self.assertEqual(len(data),172032)
        values=joint.decode(data)
        for key,pair in used.items():
            for r,v in zip(pair,values[key],strict=True):
                self.assertTrue(t.equal(r,v))

    def test_clamp(self):
        x=t.zeros(3,24,128)
        x[:,:,0]=30.
        x[0,:,0]=5.
        cap=x.clone()
        cap[1:,:,0]=joint.RADIUS
        keys=t.randn(4,24,128)
        logits=t.einsum('bhd,shd->bhs',cap,keys)/math.sqrt(128)
        diag=joint.measure(x,x*.1,cap,keys,logits,t.zeros(3,24))
        self.assertEqual(diag['before'],48)
        self.assertEqual(diag['entered'],0)
        self.assertAlmostEqual(diag['radial_ss'],432.,places=5)
        self.assertAlmostEqual(diag['derivative_ss'],6.,places=5)
        self.assertAlmostEqual(diag['actual_ss'],6.,places=5)
        self.assertLess(max(diag['tv'][24:]),1e-12)

if __name__=='__main__':unittest.main()
