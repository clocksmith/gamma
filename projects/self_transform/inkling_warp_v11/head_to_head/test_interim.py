import json,tempfile,unittest
from pathlib import Path
import interim,recount
from test_recount import fixture,dump,lines
from first import primary_roster
import decision_check,query_score

class Interim(unittest.TestCase):
    def test_intersection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            fixture(root)
            complete=recount.summary(root)
            du,sh,cs,qu=(root/f for f in ('duel','signed','coupling','query'))
            for name in ('retention.jsonl','predictions.jsonl'):
                subset=[v for v in recount.rows(sh/name) if v['arm'] not in interim.PENDING]
                lines(sh/'primary'/name,subset)
            keep=recount.read(sh/'retain.json')
            manifest=recount.read(du/'manifest.json')
            with primary_roster():
                copy=root/'compact'
                copy.mkdir()
                for file in ('predictions.jsonl','retention.jsonl'):(copy/file).symlink_to(sh/'primary'/file)
                (copy/'retain.json').symlink_to(sh/'retain.json')
                verdict=decision_check.calculate(cs/'runs',du,copy,manifest,keep)
                dump(cs/'primary'/'verdict.json',verdict)
                peer=root/'capture'
                peer.mkdir()
                (peer/'runs').symlink_to(cs/'runs')
                (peer/'verdict.json').symlink_to(cs/'primary'/'verdict.json')
                dump(qu/'primary'/'verdict.json',query_score.compute(qu/'runs',du,copy,peer))
            result=interim.expected(root)
            self.assertTrue(interim.compare(result,complete))
            panels=recount.read(du/'panels.json')
            for v in panels.values():v['rule']='Fixture'
            out=interim.render(result,panels)
            self.assertIn('Primary comparison · Development only',out['decisions.html'])
            self.assertNotIn('1,024 B',out['TABLES.md'])
            self.assertIn('](../../primary/PLAN.md)',out['TABLES.md'])
            self.assertIn('](../PLAN.md)',out['TABLES.md'])
            self.assertIn('](../../query/)',out['TABLES.md'])
            result['groups']['solo-S2']['comparisons']['integer']['all']['leads']=False
            with self.assertRaises(AssertionError):interim.compare(result,complete)
if __name__=='__main__':unittest.main()
