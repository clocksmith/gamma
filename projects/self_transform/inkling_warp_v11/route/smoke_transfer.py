"""Exercise the folded study through selection, fresh read, 100 changes and scorer replay."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import torch as t

import deploy
import audit_transfer
import joint_score
from foldcode import K,D,LOCAL
from bitcode import digest_tensor


def smoke():
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.manual_seed(34)
    class Fixture:
        pass
    m=Fixture()
    head=t.randint(14600,15990,(64,D)).short().view(t.bfloat16)
    m.d={'lm_head.weight':head}
    base=digest_tensor(head)
    here=Path(__file__).resolve().parent
    config=here if (here/'panel.json').is_file() else here.parent/'bithead'
    panel=deploy.loaded(config/'panel.json')
    arms=deploy.loaded(config/'roster.json')
    centers=t.randn(K,D)*.2
    trace=[]
    def emit(tag,**kw):
        trace.append(dict(event=tag,rss_kib=1,**kw))
    def ready():
        emit('loaded',threads=6,root=base)
        return m,None,None,emit,base
    def fake(model,tok,Paths,tables,p,part,emit,repeat):
        n=(len(p[part]) if part!='retain' else 16)
        h=t.randn(n,D,generator=t.Generator().manual_seed(n))
        if part!='retain':
            h+=centers[[k for _,k,_ in p[part]]]
        emit('packed',part=part,repeat=repeat,block=0,nodes=n,sha=digest_tensor(h))
        emit('features',part=part,repeat=repeat,sha=digest_tensor(h),seconds=1.)
        return h
    old=Path.cwd()
    f=deploy.fitting
    r=deploy.runtime
    with TemporaryDirectory() as path:
        try:
            os.chdir(path)
            for name in ('panel.json','retain.json'):
                Path(name).write_bytes((config/name).read_bytes())
            deploy.write(dict(initial=base),Path('initial.json'))
            with (patch.object(deploy,'load',return_value=({},panel)),
                  patch.object(deploy,'ready',ready),patch.object(deploy,'extract',fake),
                  patch.object(deploy,'IDS',LOCAL),
                  patch.object(deploy,'fitting',lambda *x:f(*x,ids=LOCAL)),
                  patch.object(deploy,'runtime',lambda *x:r(*x,ids=LOCAL))):
                deploy.execute()
            rows=''.join(json.dumps(z)+'\n' for z in trace)
            Path('trace.jsonl').write_text(rows)
            ref=Path('first')
            (ref/'runs').mkdir(parents=True)
            (ref/'trace.jsonl').write_text(rows)
            deploy.write({'full_head':base},ref/'audit.json')
            deploy.write(dict(base={'retention':{'sha':trace[-1]['retention']}}),ref/'runs/timings.json')
            report=audit_transfer.audit('.',ref)
            assert report['perfect_replay'] and report['blocks_matched']==4
            # Synthetic controls for the separate scorer. Scores are irrelevant.
            ids=[i for i,_,_ in panel['assess']]
            dummy=[dict(arm=k,indices=ids,predicted=[0]*len(ids)) for k in arms['arms']]
            pred=[json.loads(s) for s in Path('runs/predictions.jsonl').read_text().splitlines()]
            assert joint_score.evaluate(panel,arms,dummy,pred)['holm_family_size']==16
            damaged=deploy.loaded('runs/transitions.json')
            damaged[76]['sha']='0'*64
            Path('runs/transitions.json').write_text(json.dumps(damaged))
            try:
                audit_transfer.audit('.',ref)
            except ValueError as e:
                assert 'bad state' in str(e)
            else:
                raise RuntimeError('fault not detected')
            print('Synthetic replay passed. Incorrect transition rejected.')
        finally:
            os.chdir(old)


if __name__=='__main__':
    smoke()
