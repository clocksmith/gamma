"""Synthetic smoke with all candidates. No trained weights or questions."""
import json
import tempfile
from pathlib import Path

import torch as t

from choose import fit
from controls import factors
import bench
from switches import exercise


if __name__=='__main__':
    t.set_num_threads(2)
    t.set_grad_enabled(False)
    t.manual_seed(9471)
    centroids=t.randn(64,2304)*.25
    w=t.randn(64,2304)*.02
    def sample(n):
        y=t.arange(64).repeat(n)
        return centroids[y]+t.randn(len(y),2304),y,[f'synthetic label {j}' for j in y]
    head=(t.randn(128,2304)*.02).bfloat16()
    head[bench.IDS]=w.bfloat16()
    w=head[bench.IDS].float()
    root=bench.digest_tensor(head)
    events=[]
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        log=fit(p,root,w,sample(8),sample(4),json.loads(Path('roster.json').read_text())['arms'],
                lambda tag,**kw:events.append(tag))
        assert events.count('candidate')==92 and events[-1]=='locked'
        for name,choices in log['records'].items():
            packet=(p/(name+'.bin')).read_bytes()
            if packet[:4]==b'LR01':
                a,b=factors(root,packet)
                assert t.isfinite(a).all() and t.isfinite(b).all()
            assert len(choices)==4
        arms=json.loads(Path('roster.json').read_text())['arms']
        h,_,text=sample(2)
        pred,costs,base=bench.evaluate(head,h,text,h[:16],root,arms,log,p,lambda *a,**kwargs:None)
        assert set(pred)==set(costs)==set(arms)
        assert bench.digest_tensor(head)==root
        seq=exercise(head,root,(p/'BF01.bin').read_bytes(),lambda *a,**kw:None)
        assert len(seq)==100 and bench.digest_tensor(head)==root
        print(len(events)-1,'settings,',log['total_seconds'],'seconds')
