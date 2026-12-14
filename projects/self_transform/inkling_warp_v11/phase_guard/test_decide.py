"""Small outcome and corruption tests for the independent reader."""
import unittest
from guard_judge import ledger,score,summary,gap,wins,NAMES,RUN

class Check(unittest.TestCase):
    def test_score(self):
        keys={'a':{'gold':'YES','pair':0},'b':{'gold':'NO','pair':0}}
        base={'a':0,'b':-2}
        adv={'a':3,'b':0}
        z=score(adv,base,keys,'val')
        self.assertEqual(z,dict(correct=2,fixed=['a'],lost=[],pairs=1,ordered=1))
        self.assertEqual(gap(base,adv),dict(changes=1,error=3))
        self.assertEqual(score(base,base,keys,'val')['pairs'],0)

    def test_invalid(self):
        t=dict(group='g',arm='x',split='fit',id=1,margin=-1)
        for xs in [[],[t,t],[dict(t,margin=True)],[dict(t,id=2)],[dict(t,margin=float('nan'))]]:
            with self.assertRaises(ValueError):ledger('g',xs,{'fit':{1:1}},('x',))

    def test_change_gate(self):
        def make():
            stub={'keep':{},'more':{},'val':{}}
            for a in (*RUN,'bypass'):
                stub['keep'][a]=dict(lost=[])
                stub['more'][a]=dict(lost=[])
                stub['val'][a]=dict(correct=15,pairs=2)
            stub['val']['integer']=dict(correct=14,pairs=1)
            stub['val']['turn']=dict(correct=17,pairs=3)
            return stub
        results={k:make() for k in NAMES}
        witness=results[NAMES[-1]]
        self.assertTrue(wins(results)['binding_win'])
        witness['more']['turn']['lost']=['k']
        self.assertFalse(wins(results)['binding_win'])
        self.assertTrue(wins(results)['protected']['turn'])
        self.assertFalse(wins(results)['transfer']['turn'])
        witness['val']['turn']['correct']=14
        self.assertFalse(summary(witness,'turn'))

if __name__=='__main__':unittest.main()
