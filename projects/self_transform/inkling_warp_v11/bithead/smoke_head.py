"""Exercise the run and its independent checks with a synthetic model. Never reads a source request."""
import json
import os
from pathlib import Path
import tempfile

import torch as t

import audit_head
import bench
import extract


class Fake:
    def __init__(self):
        # Use a small synthetic head and emulate the full vocabulary beyond it.
        self.d={'lm_head.weight':(t.randn(128,2304)*.01).bfloat16()}


def exercise():
    t.set_num_threads(2)
    orig=Path.cwd()
    panel=bench.loaded('panel.json')
    groups=bench.loaded('layout.json')
    centroids=t.randn(64,2304)*.2
    events=[]
    def emit(tag,**kwargs):
        events.append(dict(event=tag,rss_kib=0,**kwargs))
    def ready():
        model=Fake()
        root=bench.digest_tensor(model.d['lm_head.weight'])
        emit('loaded',threads=6,base_bytes=200058*2304*2,pin_s=1,checkpoint_read_s=1,root=root)
        return model,None,None,emit,root
    def features(m,tok,paths,tables,p,part,emit,repeat):
        n=sum(b['n'] for b in groups[part])
        h=t.randn(n,2304,generator=t.Generator().manual_seed(n))
        if part!='retain':
            h+=centroids[[y for i,y,z in panel[part]]]
        for q in groups[part]:
            emit('packed',part=part,repeat=repeat,n=q['n'],nodes=q['nodes'])
        emit('features',part=part,repeat=repeat,n=n,bytes=h.nbytes,sha=bench.digest_tensor(h),seconds=1)
        return h
    def parity(*_):
        for i in range(3):
            emit('packing_check',matched=True,max_logit_gap=0)
    bench.load=lambda _:({},panel)
    extract.ready=ready
    extract.extract=features
    extract.parity=parity
    bench.sentences=lambda tables,panel,part:['synthetic %d'%k for k,y,z in panel[part]]
    with tempfile.TemporaryDirectory() as td:
        try:
            os.chdir(td)
            for f in ['panel.json','layout.json','roster.json','retain.json']:
                (Path(td)/f).write_bytes((orig/f).read_bytes())
            bench.main()
            Path('fixture.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in events))
            z=audit_head.audit('runs','fixture.jsonl')
            assert z['actual_adam_updates']==5400 and z['exact_replay']
            p=Path('runs/transitions.json')
            x=bench.loaded(p)
            x[3]['digest']='0'*64
            p.write_text(json.dumps(x))
            try:
                audit_head.audit('runs','fixture.jsonl')
            except ValueError as exc:
                assert str(exc)=='state',str(exc)
            else:
                raise AssertionError('bad switch accepted')
            print('synthetic replay passed, broken peel rejected')
        finally:
            os.chdir(orig)


if __name__=='__main__':
    exercise()
