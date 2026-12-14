"""Tests for the four-way causal accounting and second objective."""
import itertools,random,unittest,math
from types import SimpleNamespace
import torch as t
import joint12 as j
import second12 as cross
import protocol12 as policy
import center12 as train
from source12 import Question,CODES


class Test(unittest.TestCase):
    def test_ideal(self):
        for outcome in range(4):
            original=[7.,-1.,5.,3.]
            a=j.target(original,"channel",outcome//2)
            b=j.target(original,"state",outcome%2)
            z=j.minus(j.add(a,b),original)
            r=j.one(outcome,original,a,b,z)
            self.assertTrue(r['solved'] and r['stable'])
            self.assertEqual(r['decision']['stack'],outcome)
            self.assertEqual(r['charged'],0.)
            self.assertEqual(r['gap'],3.)
            cross.verify(outcome,original,a,b,z,r)
            z=[v+(4 if i==(outcome^1) else 0) for i,v in enumerate(z)]
            r=j.one(outcome,original,a,b,z)
            self.assertFalse(r['solved'] or r['stable'])
            self.assertNotEqual(r['decision']['stack'],outcome)

    def test_accounting(self):
        rng=random.Random(845671)
        rows=[]
        for i in range(4096):
            z,a,b,h=[[rng.randrange(-20,21)/8 for k in range(4)] for _ in range(4)]
            r=j.one(i%4,z,a,b,h)
            cross.verify(i%4,z,a,b,h,r)
            rows.append(r)
            X,Y,D=j.contrasts(z)
            logodds=2*X+math.log(math.cosh(Y+D))-math.log(math.cosh(Y-D))
            self.assertAlmostEqual(logodds,policy.odds(z,'channel'))
        record=j.summarize(rows)
        for k,v in record['transitions'].items():
            a,b=k.split('_')
            self.assertEqual(record['total'][b]-record['total'][a],len(v['gained'])-len(v['lost']))
        e=[0.]*4
        d=j.one(1,e,e,e,e)
        self.assertFalse(d['stable'])
        self.assertTrue(all(z==0 for z in d['decision'].values()))
        d['gap']=1.
        with self.assertRaises(ValueError):cross.verify(1,e,e,e,e,d)

    def test_supervision(self):
        rng=random.Random(17)
        for task in j.TASK:
            rows=[Question(i,(7,8,i),int(i%2),'') for i in range(64)]
            o=[[rng.uniform(-8,8) for k in range(4)] for i in rows]
            scores=dict(scores=o,ids=[q.idx for q in rows],sha="pin",logs=[dict(model_s=2.,head_s=.5,paths_s=.125)])
            select,c=train.supervised(rows,task,scores)
            self.assertEqual((c['bytes'],c['forward_s']),(1024,2.625))
            wanted=t.tensor([j.target(o[q.idx],task,q.y) for q in rows])
            t.testing.assert_close(select(rows[::-1]),wanted.flip(0),rtol=1e-6,atol=1e-6)
            with self.assertRaises(ValueError):select([Question(0,(7,8,0),1,'')])
            with self.assertRaises(ValueError):select([Question(1001,(8,9),1,'')])
            fake=SimpleNamespace(d={'lm_head.weight':t.eye(36,dtype=t.float32)})
            loss=train.criterion(task,select)(fake,task)
            with t.enable_grad():
                x=t.zeros((64,36),requires_grad=True)
                value,n=loss(x,rows)
                value.backward()
            self.assertEqual(n,32)
            self.assertAlmostEqual(float(value.detach()),float(wanted.square().mean()),places=5)
            e=-2*(wanted-wanted.mean(1,keepdim=True))/256
            t.testing.assert_close(x.grad[:,list(CODES)],e)
            self.assertEqual(float(x.grad[:,:32].abs().sum()),0.)
            z=t.zeros((64,36));z[:,32:]=30*t.atanh(wanted/30)
            self.assertLess(float(loss(z,rows)[0]),1e-11)

    def test_branch(self):
        def is_open(n=2,hit=48,lost=3):
            full=dict(joint=dict(hit=hit),composition=dict(both_singles_lost=list(range(lost))))
            return any(j.triggers(dict(admitted=list(range(n)),arms={'float-joint':full})).values())
        self.assertFalse(is_open())
        for k in [dict(n=1),dict(hit=47),dict(lost=4)]:self.assertTrue(is_open(**k))


if __name__=='__main__':unittest.main()
