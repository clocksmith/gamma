"""Generated data only. Verify tap ordering, shape, position and integrity failures."""
import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import torch as t
from capture import TAPS,NAME,Capture,digest,Attention
from check_capture import audit

class Test(unittest.TestCase):
    def test_taps(self):
        hook=Capture(None)
        ends=list(range(2,18))[::-1]
        hook.start(SimpleNamespace(ends=ends))
        data=t.arange(19*3072,dtype=t.float32).view(19,3072)
        with patch.object(Attention,'read',return_value=data):
            for m,i in enumerate(TAPS):
                hook.read(data+m,i,'self_attn.o_proj.gate_proj.weight')
                hook.read(data+m,i,NAME)
        self.assertEqual(len(hook.inputs),15)
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'key'
            r=hook.save(p)
            self.assertEqual(r['sha'],digest(p.read_bytes()))
            raw=t.frombuffer(bytearray(p.read_bytes()),dtype=t.float32).view(15,16,3072)
            for m,key in enumerate(raw):
                t.testing.assert_close(key,data[ends]+m,rtol=0.,atol=0.)
            hook.start(SimpleNamespace(ends=ends))
            with self.assertRaises(ValueError):hook.save(Path(root)/'x')
            with self.assertRaises(ValueError):hook.read(data[:,:128],17,NAME)

    def test_auditor(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            def dump(name,x):(root/name).write_text(json.dumps(x))
            prior=dict(base='z',common={},shift={'0':'0','6':'6'})
            dump('complete.json',dict(final='z',elapsed_s=1.))
            for i,uses in enumerate((0,44,192,192,192,192,240,352,240,240)):
                prior['common'][str(i)]=str(i)
                r={'index':i,'panels':{}}
                for part in ('common','shift'):
                    tap=dict(calls=TAPS,shape=[15,16,3072],size=2949120,sha=digest(f'{i}{part}'.encode()))
                    r['panels'][part]=dict(tap=tap,logits=str(i),uses=352,overlaid=uses)
                dump(f'{i:02d}.json',r)
            self.assertEqual(audit(root,prior)['digest_replays'],12)
            prior['common']['2']='x'
            with self.assertRaises(ValueError):audit(root,prior)
if __name__=='__main__':unittest.main()
