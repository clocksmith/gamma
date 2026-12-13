import unittest,contextlib,io
from score_signed import evaluate, INT8
from test_signed import synthetic
from table_signed import present, GROUPS

def ledger():
    costs=[]
    for g in GROUPS:
        for size in (512,1024,2048):
            row=dict(group=g,size=size,train_s=1,fit_rescore_s=.5,backward_s=.8,
                     encode_commit_s=.01,wall_s=18,cache_bytes=100,peak_kib=1100,base_dev_s=1,
                     replay_val=32,replay_other=16,tests={})
            for name in ['walsh'+str(size),*(INT8 if size==512 else ())]:
                entry=dict(displacement={str(i):dict(changed=800,relative=.1) for i in (17,23)},
                           install_s=.4,undo_s=.4,dev_s=1.)
                if name in INT8:entry['conversion']=dict(arm=INT8[name],read_s=.05,encode_s=.002,dev_s=1.5)
                row['tests'][name]=entry
            costs.append(row)
    return dict(costs=costs,stack=dict(transitions=12,states=list(range(6))))

class Tables(unittest.TestCase):
    def test_fixed_groups(self):
        report=evaluate(*synthetic())
        with contextlib.redirect_stdout(io.StringIO()) as out:present(report,ledger())
        self.assertEqual(out.getvalue().count('| solo-S4 | walsh512 |'),3)
        self.assertIn('| binding-S1 | plain_lora | 50.00 | 2.00 | 1.50 | 1.00 |',out.getvalue())
        self.assertIn('| solo-S2 | walsh512 | yes | +4 | +4 | yes |',out.getvalue())
    def test_absent_cost(self):
        r=ledger()
        r['costs'][0]=r['costs'][1]
        with self.assertRaises(AssertionError),contextlib.redirect_stdout(io.StringIO()):
            present(evaluate(*synthetic()),r)
