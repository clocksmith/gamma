"""Known-positive and tie cases. Every synthetic record is independent of model outputs."""
import unittest
import query_score as q
import copy

class Scores(unittest.TestCase):
    def setUp(self):
        self.g=q.d.GROUPS[0]
        self.pairs={(self.g,s):[(str(i)+'p',str(i)+'n') for i in range(k)] for s,k in [('fit',24),('val',16)]}
        def scores(n,k):
            return {f'{i}{token}':(flag*4. if i<k else -flag*4.) for i in range(n)
                    for token,flag in [('p',1),('n',-1)]}
        self.fit={a:scores(24,24) for a in q.TRAIN}
        self.test={a:scores(16,16 if a=='integer' else 9) for a in q.DEV}
        self.stay={a:{'1':1.} for a in q.DEV}
        self.prev=dict(validation=dict(q16=dict(correct=18,complete_pairs=9)))
    def run_case(self):
        return q.evaluate(self.g,self.pairs,self.fit,self.test,self.stay,{'1':'YES'},
                          {'1':1.},self.test['qbase'],self.prev)
    def panel(self):
        v=self.run_case()
        return q.summary({g:copy.deepcopy(v) for g in q.d.GROUPS})
    def test_pass(self):
        v=self.panel()
        self.assertTrue(v['useful_binding'] and v['broader_binding'])
        self.assertFalse(v['promotion'])
    def test_equal(self):
        self.test['activation']=self.test['integer']
        v=self.panel()
        self.assertTrue(v['useful_binding'])
        self.assertFalse(v['broader_binding'])
        self.test['lora']=self.test['integer']
        self.assertFalse(self.panel()['useful_binding'])
    def test_weak(self):
        for uid in self.fit['lora']:self.fit['lora'][uid]=1.
        v=self.run_case()
        self.assertTrue(v['edge'])
        self.assertFalse(v['over_fit'])
    def test_failure(self):
        self.stay['integer']['1']=-1.
        self.assertFalse(self.panel()['useful_binding'])
        with self.assertRaises(ValueError):
            q.bucket([{'group':self.g,'arm':'integer','split':'fit','id':'other','margin':0}],
                     self.g,'fit',q.TRAIN,{'id'})

if __name__=='__main__':unittest.main()
