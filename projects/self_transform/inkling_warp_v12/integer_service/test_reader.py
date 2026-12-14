"""Functional tests for the original, the two overlays and both integer paths.

The dummy owner has no attention model or prompt. Its weights at these three sites
are the real checkpoint and the old numerical fixture including rank-one H.
"""
import sys,types,json
from pathlib import Path
import numpy as np
import torch as t
from holder import read,owner,load
from registry import index
from install import load_both
from reader import Reader,rs
from product import require,H,W
import check_registry,packets


def refuses(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('refusal')


def test():
    t.set_grad_enabled(False)
    w=read()
    src=owner.flat(w)
    fake=types.SimpleNamespace(active=[],d={j:0 for j in range(819)},layers=[{} for i in range(24)],conv=None,dist=None)
    p=Reader(fake,w)
    files=check_registry.files()
    files['H']=(Path(__file__).resolve().parent/'../generation/functions-run/q2.bin',packets.Q2)
    f,blocks,_=packets.unpack(files,legacy=True)
    states,stats=load_both(w,f,load('fixture.json'))
    p.owners=states
    refuses(lambda:p.activate(True))
    x=t.from_numpy(np.random.default_rng(3590).normal(size=(3,W)).astype('f4'))
    seen={}
    for arm in ['base','fused','library','embedded','index','back']:
        pair=arm in ('fused','library')
        if arm in states:
            states[arm].switch('HMP')
            refuses(lambda:p.activate())
            p.activate(True)
        else:p.activate(False,[blocks[k] for k in 'HMP'] if pair else (),arm=='library')
        p.busy=True
        refuses(lambda:p.activate())
        p.calls.clear()
        items=[]
        for i in (11,17,11,17,11,17,23):
            z=p.read(x,i,rs.bp.O)
            require(z.shape==(3,H) and bool(t.isfinite(z).all()),'read')
            items.append(z)
        p.verify()
        p.busy=False
        seen[arm]=t.stack(items)
        require(p.stats()['calls']==7,'calls')
        p.activate()
        if arm in states:states[arm].switch('')
        require(owner.flat(w)==src and not p.active,'original')
    for x in states.values():x.close()
    require(t.equal(seen['back'],seen['base']),'raw identity')
    require(not t.equal(seen['embedded'],seen['index']),'carrier')
    require(t.allclose(seen['fused'],seen['library'],atol=1e-5,rtol=1e-5),'unmerged')
    return dict(source=src,visits=7,arms=list(seen),distance={k:float((v-seen['fused']).norm())
         for k,v in seen.items()},threads=stats['threads'],bits=stats['vector_bits'])


if __name__=='__main__':
    require(sys.argv[1:]==['--fixture'],'mode')
    print(json.dumps(test(),sort_keys=True,indent=1))
