import unittest,io,contextlib
import table_cs as tab
import test_decisions as cases

class Table(unittest.TestCase):
    def test_group_checks(self):
        c=cases.Verdict();c.setUp()
        val=c.run_case()
        row=dict(gradient=1e-5,cache_bytes=4608,cache_s=1,peak_kib=64,seconds=200,
            factor='bea41bddeac29b2df68fc560ce10475f0a81ec3589a454d92f442e78f8578b4f',
            changed=6887424,norm=120,evaluation={a:(1,2) for a in tab.FITTED},
            arms={a:dict(final_movement=10,terminal_gap=.00001,install_s=.2,
                         inverse_s=.2,false_improvements=3,fit_s=17) for a in tab.FITTED})
        scores=dict(blind_locked=True,promotion=False,groups=dict.fromkeys(tab.GROUPS,val))
        f=io.StringIO()
        with contextlib.redirect_stdout(f):tab.show(scores,dict.fromkeys(tab.GROUPS,row))
        self.assertEqual(f.getvalue().count(' | coupling | +4 | +4 | yes | yes |'),5)
        scores['promotion']=True
        with self.assertRaises(AssertionError):tab.show(scores,dict.fromkeys(tab.GROUPS,row))
