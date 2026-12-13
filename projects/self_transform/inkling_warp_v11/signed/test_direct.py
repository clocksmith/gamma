"""Single small recurrent graph, exactly 25 updates and cold replay after training."""
from pathlib import Path
import torch as t
import tempfile,types
from unittest import TestCase
from unittest.mock import patch
from contextlib import ExitStack
import direct as D
import lattice as L

class FitTests(TestCase):
    def test_replay(self):
        with ExitStack() as ctx:
            t.manual_seed(53)
            out=Path(ctx.enter_context(tempfile.TemporaryDirectory()))
            L.design.cache_clear()
            ctx.callback(L.design.cache_clear)
            ctx.enter_context(patch.multiple(L,H=12,W=12,N=512,PART=4))
            roots=[]
            model=types.SimpleNamespace(layers={})
            for s in L.SITES:
                w=t.randn(12,12).half().float()*.125
                scale=w.abs().amax(1,keepdim=True)/16384
                q=(w/scale+.5).floor().short()
                roots.append(L.sha(q,scale))
                model.layers[s]={L.WEIGHT:w}
            ctx.enter_context(patch.object(L,'Q16',tuple(roots)))
            state=L.State(model)
            samples=[dict(id=str(j),pair=j//2,gold='YES' if j%2 else 'NO') for j in range(48)]
            def fixture(n):
                x=t.randn(n,12)
                def margins(m,active):
                    self.assertFalse(active)
                    if m._resume is None:
                        h=x.tanh()
                        if m._save_prefix:m._capture=(x,(x,),(x,[x]),h)
                    else:h=m._resume[-1]
                    for i in (17,17,17,23):h=h+.5*(h@m.layers[i][L.WEIGHT].T).tanh()
                    return h[:,0]-h[:,1]
                return types.SimpleNamespace(margins=margins)
            blocks=[(samples[:24],fixture(24)),(samples[24:],fixture(24))]
            events=[]
            def emit(event,**kw):events.append(dict(event=event,**kw))
            with t.no_grad():payload,roots,raw=D.fit(state,blocks,'solo-S2',512,out,emit)
            self.assertEqual(state.roots(),L.Q16)
            self.assertEqual(D.evaluate(model,blocks),raw)
            self.assertEqual(len([r for r in events if r['event']=='update']),25)
            self.assertEqual(len(payload),512)
            self.assertTrue(all(r['changed']>0 for r in D.measure(state,payload).values()))
            seen=D.time_change(state,add=payload)
            self.assertEqual(seen['codes'],roots)
            self.assertNotEqual(raw,D.evaluate(model,blocks))
            state.change(remove=payload)
            self.assertEqual(state.roots(),L.Q16)
