"""Verify the independent grade on all common quantities without loading any actual labels."""
import unittest,copy
import test_signed as ts
import test_decisions as tc
import test_query_score as tq
import first

def primary(rows):
    return [r for r in rows if r['arm'] not in ('walsh1024','walsh2048')]

class Controls(unittest.TestCase):
    def test_signed(self):
        data,fit,obs,extra,keep=ts.synthetic()
        ref=first.w.evaluate(data,fit,obs,extra,keep)
        with first.primary_roster():
            main=first.w.evaluate(data,fit,obs,primary(extra),primary(keep))
            first.common(main,ref)
            for e,k in [(primary(extra)[:-1],primary(keep)),(primary(extra),primary(keep)[:-1]),
                        (extra,primary(keep)),(primary(extra),keep)]:
                with self.assertRaises(ValueError):first.w.evaluate(data,fit,obs,e,k)
        self.assertEqual(first.w.WALSH,ts.WALSH)
        altered=copy.deepcopy(main)
        altered['groups'][first.d.GROUPS[0]]['validation']['walsh512']['correct']+=1
        with self.assertRaises(ValueError):first.common(altered,ref)

    def test_output(self):
        fixture=tc.Verdict()
        fixture.setUp()
        ref=fixture.run_case()
        with first.primary_roster():
            early=fixture.run_case()
            self.assertNotIn('walsh2048',early['validation'])
            first.common(early,ref)

    def test_query(self):
        fixture=tq.Scores()
        fixture.setUp()
        early=fixture.panel()
        fixture.prev['validation']['walsh2048']=dict(correct=32,complete_pairs=16)
        full=fixture.panel()
        self.assertTrue(early['broader_binding'])
        self.assertFalse(full['broader_binding'])
        first.common(early,full)
        with self.assertRaises(ValueError):first.common(full,early)

if __name__=='__main__':unittest.main()
