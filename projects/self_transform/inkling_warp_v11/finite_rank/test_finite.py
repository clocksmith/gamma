from pathlib import Path
import hashlib
import numpy as np
import tempfile,unittest

import interpolate,assess

class TestFinite(unittest.TestCase):
    def test_fixture(self):
        rng=np.random.default_rng(1478)
        x=rng.normal(0,.5,(64,80)).astype('float32')
        w=rng.normal(0,.1,(64,80)).astype('float32')
        y=rng.permutation(64).astype(int)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            meta=interpolate.build(x,y,w,p)
            z=assess.inspect(p,meta,x,y,w.astype('float64'))
            self.assertTrue(z['pass_joint'])
            for key in ['single3.raw.f32','single3.cap.f32','single.bin']:
                s=(p/key).read_bytes()
                a=np.frombuffer(s,dtype='float32').copy()
                a[:]=7
                (p/key).write_bytes(a)
                d=meta['seals'][key]
                meta['seals'][key]=hashlib.sha256(a).hexdigest()
                with self.assertRaisesRegex(ValueError,'cap|drift'):assess.inspect(p,meta,x,y)
                meta['seals'][key]=d
                (p/key).write_bytes(s)
    def test_ties(self):
        a=assess.decisions(np.asarray([[2.,2],[2,2],[2,1],[2,1]]),np.array([0,1,0,1]))
        self.assertEqual([a[k] for k in ['correct','strict','tie_losses','correct_class_tied']],[2,1,1,2])
if __name__=='__main__':unittest.main()
