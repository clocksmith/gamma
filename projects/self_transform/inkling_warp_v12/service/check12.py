"""Tests for the fit order, labeling, controls and the independent adjudicator."""
from pathlib import Path
import json,sys,os,unittest
from types import SimpleNamespace
import protocol12 as p
import source12 as s
import judge_service as j

class Test(unittest.TestCase):
    def test_truth(self):
        self.assertEqual([s.code(k) for k in range(8)],[0,1,0,1,2,3,2,3])
        for task in j.TASK:
            for z in range(4):
                values=[10.*(k==z) for k in range(4)]
                self.assertEqual(s.label(z,task),j.bit(z,task))
                self.assertEqual(p.odds(values,task)>0,bool(j.bit(z,task)))
        self.assertEqual(p.threshold([-2,-1,1,2],[0,0,1,1]),0.)
        self.assertEqual(p.rule('Card payment rejected.'),1)
        self.assertEqual(p.rule('Pending cash withdrawal.'),2)

    def test_order(self):
        for task in j.TASK:
            fake=[s.Question(q,(q,q*3,21),int(q>=32),'') for q in range(64)]
            plan={task:[dict(index=x.idx,sha=s.pin(x.ids),gold=x.y) for x in fake]}
            initial=dict(taps={str(k):dict(calls=v,relative=0.) for k,v in [(11,3),(17,3),(23,1)]},
                         initial=1.,inputs=64,total_s=6.,sha=s.pin([[q.idx for q in b] for b in p.groups(fake,0)]))
            trace=[dict(step=8*i+k,epoch=i+1,ids=[q.idx for q in b],loss=0.,grad=.5,measure=8,s=1.)
                   for i in range(3) for k,b in enumerate(p.groups(fake,i+1))]
            result=j.fit_trace(plan,task,initial,trace)
            self.assertEqual(result['charged_s'],30.)
            trace[4]['ids'].reverse()
            with self.assertRaises(ValueError):j.fit_trace(plan,task,initial,trace)

    def test_joint(self):
        plan={'dev':[dict(gold=i) for i in range(4)]}
        correct=[0,1,2,3]
        frozen=[0]*4
        # Two perfect single decisions still allow completely wrong joint behavior.
        a=[0,0,2,2];b=[0,1,0,1]
        fail=[3,2,1,0]
        c=j.together(a,b,fail,plan)
        self.assertEqual([c['separate'],c['joint']],[4,0])
        self.assertEqual(j.evaluate(plan,correct,frozen)['state']['net'],2)
        self.assertEqual(j.evaluate(plan,correct,frozen)['joint']['net'],3)
        self.assertEqual(j.winner([1,1,0,-1]),0)

    def test_loss(self):
        import torch as t
        import live12
        fake=SimpleNamespace(d={'lm_head.weight':t.eye(36)})
        for task in j.TASK:
            obj=live12.train_loss(fake,task)
            y=[SimpleNamespace(y=j.bit(z,task)) for z in range(4)]
            a=t.zeros(4,36);a[:,32:]=t.eye(4)*3
            with t.enable_grad():
                a.requires_grad_(True)
                z,hit=obj(a,y)
                z.backward()
            self.assertEqual(hit,4)
            self.assertTrue(0.<float(z.detach())<.1)
            self.assertTrue(bool(t.isfinite(a.grad).all()) and float(a.grad.norm())>0.)

if __name__=='__main__':unittest.main()
