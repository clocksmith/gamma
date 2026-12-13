import io,json,sys,types,importlib,unittest
from unittest.mock import patch
from interaction import calc
import torch
class Test(unittest.TestCase):
    def test_multisets(self):
        calls=[]
        def margins(m,active):
            calls.append(active)
            return torch.arange(16.)-9+sum(active)+(3 if active==[1,2] else 0)
        run=types.SimpleNamespace(initialize=None,Paths=None,encode=None,read=None,data=None,
                                  emit=lambda *args,**kwargs:None,t=torch)
        with patch.dict(sys.modules,run=run):
            trial=importlib.import_module('ablate')
        f=io.StringIO()
        rows=[dict(id='u'+str(i),gold='YES') for i in range(16)]
        trial.run(types.SimpleNamespace(),rows,types.SimpleNamespace(margins=margins),
                  dict(A=1,B=2,R=3),f)
        self.assertEqual(calls,[[],[1],[2],[3],[1,1],[1,2],[1,3],[2,2],[2,3],[3,3],[2,1]])
        recs=list(map(json.loads,f.getvalue().splitlines()))
        self.assertEqual(len(recs),176)
        result=calc(recs,rows)
        self.assertEqual(result['errors'],3)
        self.assertEqual(result['max_abs'],3)
        self.assertEqual(result['correct'],9)
        with self.assertRaises(ValueError):
            trial.run(None,rows[:15],None,None,f)
if __name__=='__main__':unittest.main()
