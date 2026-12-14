"""Verify the actual solver on one full-size synthetic grid. No network or model."""
import hashlib,tempfile,json,os,unittest
from pathlib import Path
from unittest.mock import patch
import torch as t
import loop_program as lp
import loop_live

class Grid:
    def __init__(self,keys,rows=2304):
        self.q={k:t.randint(-16384,16385,(rows,3072),dtype=t.int16) for k in keys}
        self.scale={k:t.full((rows,1),2.**-18) for k in keys}
        self.initial=self.snapshot()[0]
    def snapshot(self):
        c={f'model.layers.{i}.'+k:lp.sha(v) for (i,k),v in self.q.items()}
        return dict(root=lp.sha(json.dumps(c).encode()),codes=c),0.

class GridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t.set_num_threads(1)
        t.set_grad_enabled(False)
        t.manual_seed(29013)
    def test_real_codecs(self):
        # Check all five branches, including physical complex composition on the weights.
        key=lp.KEYS[0]
        g=Grid([key])
        param={key:(t.randn(32,3072)*.004,t.randn(2304,32)*.004)}
        prior={str(key[0]):dict(initial=lp.sha(g.q[key],g.scale[key]),
                sha='a'*64,factor=lp.sha(*param[key]),packets={k:dict(packet='') for k in lp.ARMS})}
        with patch.object(lp,'KEYS',(key,)),patch.object(lp,'read',return_value=prior):
            with patch.object(Path,'read_bytes',return_value=lp.bm.alphabet_bytes('phase')):
                packets,roots,info=lp.prepare(g,param,'a'*64)
            self.assertEqual(len(packets),5)
            states=[]
            for name,packet in packets.items():
                changed,m=lp.move(g,roots,packet,g.initial,1)
                self.assertEqual(m['bytes'],21760)
                self.assertEqual(m['changed'],[4])
                states.append(changed['root'])
                same,n=lp.move(g,roots,packet,changed,-1)
                self.assertEqual(same,g.initial)
            self.assertGreaterEqual(len(set(states)),3)
    def test_last_bad(self):
        g=Grid(lp.KEYS,1)
        roots={k:lp.sha(g.q[k],g.scale[k]) for k in lp.KEYS}
        payload={k:bytes(21760) for k in lp.KEYS}
        writes=[]
        def decode(b,site,root):
            return site,None,None,True
        def inspect(q,s,a,b,w,m,direction,write):
            if write:writes.append(a)
            if a==23:raise ValueError('late overflow')
        with patch.object(lp.bm,'decode',decode),patch.object(lp.bm,'walk',inspect):
            with self.assertRaisesRegex(ValueError,'late overflow'):
                lp.move(g,roots,payload,g.initial,1)
        self.assertEqual(writes,[])
        self.assertEqual(g.snapshot()[0],g.initial)
    def test_roster(self):
        self.assertEqual(len(set(lp.KEYS)),20)
        self.assertEqual(sum(3 if 6<=i<=17 else 1 for i,n in lp.KEYS),44)

if __name__=='__main__':unittest.main()
