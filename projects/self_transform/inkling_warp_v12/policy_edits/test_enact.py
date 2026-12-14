"""No training, no task responses. Exercise exactly the shared stack and both policy judges."""
import unittest,tempfile,hashlib,os,json
from pathlib import Path
import numpy as np
import torch as t
import group_fit,group_ops
import enact,score_enact
import audit_enact as audit
from policy_audit import expected,tally,rows
from policy_data import render
from check_policy import pointwise


class Tests(unittest.TestCase):
    def test_enrollment(self):
        with self.assertRaises(ValueError):list(enact.sequence('','sibling'))
        for admitted in ('A','B','AB'):
            for arm in audit.ARM:
                actual=[(a,b,list(c)) for a,b,c in enact.sequence(admitted,arm)]
                self.assertEqual(actual,list(audit.steps(admitted,arm)))
                self.assertFalse(actual[-1][0])
                self.assertEqual(len({b for _,b,_ in actual}),len(actual))
                if len(admitted)==1:
                    self.assertEqual(len(actual),2)
                    self.assertTrue(all('AB' not in groups for _,_,groups in actual))
                if admitted=='AB' and arm=='sibling':
                    self.assertTrue(any(a[0]=='AB' and b[:2]==('B','peel') for a,b in zip(actual,actual[1:])))
        x={k:4 for k in audit.ARM}
        self.assertTrue(audit.qualifying(6,6,x,[])['attribution'])
        self.assertFalse(audit.qualifying(6,6,x,['lost'])['solo'])
        self.assertFalse(audit.qualifying(6,7,x,[])['solo'])
        x['no-spin']=5
        self.assertFalse(audit.qualifying(6,6,x,[])['attribution'])
        self.assertTrue(audit.qualifying(6,6,x,[])['compact'])
        x['q2']=5
        self.assertFalse(audit.qualifying(6,6,x,[])['compact'])
        y={'A':7,'B':6,'AB':10,'BA':11}
        self.assertTrue(audit.combination(y,dict(AB=[],BA=[])))
        self.assertFalse(audit.combination(y,dict(AB=[],BA=['lost'])))
        self.assertFalse(audit.combination(dict(y,A=8),dict(AB=[],BA=[])))

    def test_compare(self):
        for scene in rows().values():
            for key,expected_pair in scene.items():
                p=pointwise(render(*expected_pair),*expected_pair)
                self.assertTrue(p['passed'])
                self.assertEqual(tally(p,expected_pair),p['hits'])
                wrong=pointwise(render(1,2),*expected_pair)
                self.assertEqual(tally(wrong,expected_pair),wrong['hits'])

    def test_path(self):
        rng=np.random.default_rng(893)
        matrices={k:rng.integers(-50000,50000,size=(10,3072)).astype('f4')/(1<<23) for k in group_ops.SITES}
        engine=group_ops.Runtime(matrices,os.environ['LIFT'],mini=True)
        gen=t.Generator().manual_seed(43)
        p={}
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            for name in 'AB':
                start={k:(t.randn((2304,1),generator=gen),None,None,None) for k in group_ops.SITES}
                learner=group_fit.Learner(start,0,3)
                for theta in learner.param.values():theta.normal_(0.,18.,generator=gen)
                p[name]=learner.packet()
                (d/'sibling.bin').write_bytes(p[name])
                audit.payload(d/'sibling.bin','sibling')
                for label,mode in enact.ls.DROP.items():
                    drop=group_ops.ablate(p[name],mode)
                    f=d/(label+'.bin')
                    f.write_bytes(drop)
                    audit.payload(f,label)
                    # Change a protected coefficient and repair the seal.
                    old=bytearray(drop[:-32])
                    old[407]^=1
                    f.write_bytes(old+hashlib.sha256(old).digest())
                    with self.assertRaises(ValueError):audit.payload(f,label)
        observed={}
        for state,tag,which in enact.sequence('AB','sibling'):
            result=engine.move(tuple(p[k] for k in state))
            if tag=='peel':
                self.assertEqual(result['states'],observed['B'])
                self.assertEqual(result['steps'],9)
            observed[tag]=result['states']
        self.assertNotEqual(observed['AB'],observed['BA'])
        self.assertEqual(group_ops.anchors(matrices),engine.root)


if __name__=='__main__':unittest.main()
