"""Two synthetic classes with a dummy head. Never touches Inkling or the public data."""
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch as t
import deploy_turns as job
import train_turns as solver
from test_native import toy
from actor import rows_hash
from turns import sha


def smoke():
    t.set_num_threads(1)
    rng=np.random.default_rng(89)
    q=rng.integers(0,128,(4,2304),dtype='<u2')
    z=rng.integers(102,106,q.shape,dtype='<u2')
    raw=(q|(z<<7))
    head=t.from_numpy(raw).view(t.bfloat16)
    pin=sha(raw)
    ids=[0,3]
    root=rows_hash(raw,ids)
    h=t.tensor(rng.standard_normal((26,2304)),dtype=t.float32)
    obs=t.arange(len(h))%2
    o=toy()
    events=[]
    def emit(kind,**rec):
        events.append((kind,rec))
    with tempfile.TemporaryDirectory() as path:
        out=Path(path)
        with patch.object(job,'PENALTIES',(.3,)),patch.object(job,'ARMS',('phase','triple')):
            winner=job.train_all(head,ids,root,h[:16],obs[:16],h[16:],obs[16:],o,out,emit)
            def sample(logits):
                return {'sha':job.digest_tensor(logits),'tokens':logits.argmax(1).tolist()}
            with patch.object(job,'other',side_effect=sample):
                pred,report,base=job.serve(head,h,h[:3],winner,o,out,emit)
            assert len(pred)==len(report)==2
            assert all(report[k]['sha']==report[k]['external_sha'] for k in report)
        assert sha(raw)==pin
        print('Two synthetic fits and both independent inverses passed.')


if __name__=='__main__':
    smoke()
