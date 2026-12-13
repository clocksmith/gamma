"""Synthetic smoke with all candidates. No trained weights or questions."""
import json
import tempfile
from pathlib import Path

import torch as t

from choose import fit
from controls import factors


if __name__=='__main__':
    t.set_num_threads(2)
    t.set_grad_enabled(False)
    t.manual_seed(9471)
    centroids=t.randn(64,2304)*.25
    w=t.randn(64,2304)*.02
    def sample(n):
        y=t.arange(64).repeat(n)
        return centroids[y]+t.randn(len(y),2304),y,[f'synthetic label {j}' for j in y]
    root='cd'*32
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
        print(len(events)-1,'settings,',log['total_seconds'],'seconds')
