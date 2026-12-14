"""Dry-run model-free checks with deterministic synthetic fixtures."""
from pathlib import Path
import gc,weakref,sys
import numpy as np
import torch as t
from read_cases import need
import precision_math as pm
import run_precision as app
import program12 as cl
import group_ops as gs
import site_runtime
from live_menu import menu
from backprop import TRACE,O

def check(full=False):
    root=Path(sys.argv[1])
    bank=menu(root/'functions-run',root/'images.json')
    gen=np.random.default_rng(219)
    sequence=[(k,t.from_numpy(gen.normal(size=(9,3072)).astype('f4'))) for k in TRACE]
    if full:
        import json
        from handoff import receive
        arrays=receive(sys.stdin.buffer,app.read('precision/domain.json'))
        known=[json.loads(s) for s in Path('precision/observed.jsonl').read_text().splitlines()[1:]]
    else:
        arrays={}
        known=None
        for k in gs.SITES:
            a=gen.integers(0,0x3d00,size=(8,cl.W),dtype='u4')
            a|=gen.integers(0,2,size=a.shape,dtype='u4')<<15
            a[0,:7]=[0,0x8000,1,0x8001,0x3e00,0xbeff,0x33ff]
            arrays[k]=(a<<16).view('f4')
    orig=gs.anchors(arrays)
    for arm in ('A','Q'):
        stats,controls=pm.observe(arrays,sequence,arm,bank,known)
        need(len(stats)==3 and sum(len(k['input']) for k in stats.values())==7,'passes')
        need(all(z['prior_excluded'] for z in stats.values()),'fixture')
        class Fake:
            def __init__(self):self.calls=[];self.taps=None;self.overlays=[]
            def read(self,x,i,name):return x
        call=Fake()
        captured=[]
        def verify():
            with pm.tap(call,controls['target'],captured):
                for k,x in sequence:
                    need(t.equal(call.read(x,k,O),x@controls['target'][k].T),'injection')
            need(len(captured)==7 and tuple(call.calls)==TRACE and 'read' not in vars(call),'tap')
        verify()
        probes=[weakref.ref(tensor) for b in controls.values() for tensor in b.values()]
        del controls
        gc.collect()
        need(all(p() is None for p in probes),'lingering matrices')
        for j,label in enumerate(pm.LABELS):
            s=site_runtime.Sites(arrays,j)
            install=s.move((bank[arm],))
            pm.certify(arrays,sequence,stats,label)
            if known:need(install==known[j]['singles'][arm]['install'],'previous')
            need(s.move(())['sha']==orig,'root')
        for z in stats.values():
            need(not z['methods']['reverse']['altered_on_old'],'original eligible')
            need(all(z['methods'][s]['calls'][k['step']]['matrix']['ss']>=0 for s in pm.VIRTUAL for k in z['input']),'metrics')
        print('verified',arm,len(sequence),len(arrays),orig)


if __name__=='__main__':
    need(len(sys.argv)==2 or sys.argv[2:]==['--private-weights'],'mode')
    t.set_grad_enabled(False)
    check(len(sys.argv)==3)
