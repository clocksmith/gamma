"""Checks of the two policies, demonstration isolation, and the independent interpreter."""
from pathlib import Path
import json,unittest,sys,os
from policy_data import corpus,render,inputs
from check_policy import audit,pointwise,GRID,evaluate
from policy_rules import score
from grade_policy import ARMS,grade_one


class Test(unittest.TestCase):
    def test_precedence(self):
        for j in range(4):
            for i in range(4):
                self.assertTrue(pointwise(render(i,j),i,j)['passed'])
                self.assertFalse(pointwise(render((i+1)%4,j),i,j)['passed'])
                self.assertFalse(pointwise(render(i,(j+1)%4),i,j)['passed'])
                self.assertFalse(pointwise(render(i,None),i,j)['passed'])
                self.assertEqual(evaluate(-2,-1,i,j),-9)
                self.assertEqual(evaluate(2,-1,i,j),[-8,2,-3,0][j])
                self.assertEqual(evaluate(-1,6,i,j),[-8,6,-3,0][j])
        self.assertEqual(len({tuple(evaluate(a,b,i,j) for a,b in GRID)
                              for i in range(4) for j in range(4)}),16)
        # The missing check must precede the fallback. A tie is still a present reading.
        src='fn count(a,b){if(a<0){return -8;}if(b<0){return -8;}return a+b;}'
        self.assertEqual(pointwise(src,3,0)['hits'],[49,28,0])

    def test_grammar(self):
        src=render(3,3)
        self.assertFalse(audit(src,False,3,3)['correct'])
        self.assertFalse(audit(src+'extra',True,3,3)['correct'])
        self.assertFalse(pointwise(src.replace('count','sample'),3,3)['valid'])
        self.assertFalse(pointwise('fn count(a,b){return other(a,b);}',3,3)['valid'])
        self.assertTrue(audit('def count(a,b):\n    return a+b\n',True,3,None)['recoverable'])

    def test_sets(self):
        data=corpus()
        self.assertEqual(len(ARMS),len(set(ARMS)))
        self.assertEqual(json.loads(json.dumps(score(data))),json.loads(Path('symbolic.json').read_bytes()))
        for k in ('A','B'):
            self.assertEqual(len(data[k+'-DEV']),8)
            self.assertEqual(len(data[k+'-FIT']),16)

    @unittest.skipUnless(os.getenv('POLICY_TOKENIZER'),'no tokenizer')
    def test_manifest(self):
        from tokenizers import Tokenizer
        tok=Tokenizer.from_file(os.environ['POLICY_TOKENIZER'])
        data,train,requests,m=inputs(tok)
        self.assertEqual(m,json.loads(Path('policies.json').read_bytes()))
        for k in ('A','B'):
            for v,row in zip(train[k],data[k+'-FIT'],strict=True):
                self.assertTrue(grade_one(row,v['goal'],tok)['correct'])
        for skill,by_type in requests.items():
            for name,seqs in by_type.items():
                for key,v in seqs.items():
                    p=tok.decode(v,skip_special_tokens=False)
                    for q in data['A-FIT']+data['B-FIT']:
                        want=(name=='examples' and q['key'][0] in skill and int(q['key'][-2:])<4)
                        self.assertEqual(q['text'] in p,want)
                    self.assertNotIn('return -9;',p if name!='examples' else '')

    @unittest.skipUnless(os.getenv('POLICY_GRAPH'),'stage only')
    def test_prefixes(self):
        import torch as t
        from run import tokenizer,Paths
        from run_policy import trie
        from stream12 import Shared
        _,_,requests,_=inputs(tokenizer)
        for name,table in requests.items():
            for kind,rows in table.items():
                for i in range(0,len(rows),8):
                    seqs=list(rows.values())[i:i+8]
                    p=trie(seqs)
                    self.assertLessEqual(len(p.ids),900)
                    path=Shared(p,seqs,96)
                    for j,idx in enumerate(path.paths):
                        for u,depth in enumerate(idx.tolist()):
                            past=t.where(p.dist[depth]>=0)[0]
                            self.assertTrue(t.equal(past,idx[:u+1]))
                            self.assertTrue(t.equal(p.dist[depth,past],t.arange(u,-1,-1)))
                        for lag,(w,mask) in enumerate(p.prev):
                            self.assertTrue(t.equal(w[idx[lag:]],idx[:len(idx)-lag]))
                            self.assertFalse(bool(mask[idx[:lag]].any()))

if __name__=='__main__':unittest.main()
