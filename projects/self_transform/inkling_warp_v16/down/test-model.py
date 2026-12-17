"""Algebra tests, independent dense path, deterministic recovery, opaque memory rejection."""
import sys
from pathlib import Path
import math
import numpy as np
import torch
from model import (D, H, W, K, RANKS, FORMAT, SHAPE, fixed, read, fit, rms, mix, logits,
                   check_reconstruction, Project, digest, serialize, open_file)

torch.set_num_threads(1)
values=fixed(*(Path(a).read_bytes() for a in sys.argv[1:3]))
query, kernel, norm, head=values
rng=np.random.default_rng(1701)
a=rng.standard_normal((16,6,D),dtype=np.float32)
h=rng.standard_normal((16,W,K,H),dtype=np.float32)
weights=rng.uniform(0,.5,size=(16,W,K)).astype('f4')
a[:,5]=mix(torch.from_numpy(a[:,:5]),query).numpy()
native=logits(torch.from_numpy(a[:,5]),norm,head).numpy()
raw=np.concatenate((a.reshape(16,-1),weights.reshape(16,-1),h.reshape(16,-1)),axis=1)
assert raw.shape==(16,SHAPE)
assert check_reconstruction(raw,native,values)==(0.,0.,0)
p=Project(raw,native,values)
x=torch.zeros_like(p.last)
assert torch.equal(p.scores_for(x),p.original)
target=1-p.original.argmax(-1)
profiles=[digest(bytes([k])) for k in range(3)]
for rank in RANKS:
    pair,metrics=fit(p,target,rank,17)
    assert metrics['unrounded']['loss'] < metrics['start']
    copy,_=fit(p,target,rank,17)
    assert all(torch.equal(x,y) for x,y in zip(pair,copy))
    A,B=pair
    # Explicitly modify all eight projections before the weighted expert sum.
    dense=(B@A).numpy()
    direct=np.zeros((2,D),dtype='f8')
    for step in range(W):
        part=h[:2,step].astype('f8') @ dense.T.astype('f8')
        result=(part*weights[:2,step,:,None]).sum(1)
        direct+=result*kernel[step].numpy()
    calculated=p.update(A,B)[:2]
    np.testing.assert_allclose(calculated.numpy(),direct,rtol=2e-4,atol=3e-6)
    states=torch.from_numpy(a[:2,:5].copy())
    states[:,4]+=calculated
    raw_reply=logits(mix(states,query),norm,head)
    assert torch.max(abs(p.scores_for(p.update(A,B))[:2]-raw_reply))<2e-4
    for mode,tensors in [('shared',[pair]),('activated',list(zip(A.chunk(2,0),B.chunk(2,1))))]:
        user,tag,other=profiles
        b=serialize(user,tag,mode,rank,tensors)
        broken=b[:-1]+bytes([b[-1]^1])
        assert len(b)==FORMAT.size+32+rank*(D+H)*2
        decoded=open_file(b,digest(b),user,tag,mode,rank)
        for t,y in zip(tensors,decoded,strict=True):
            assert all(torch.equal(l,k) for l,k in zip(t,y,strict=True))
        for body,approved,owner,j in [(b,digest(b),other,tag),(b,digest(b),user,other),
                                      (broken,digest(b),user,tag),(broken,digest(broken),user,tag)]:
            try:open_file(body,approved,owner,j,mode,rank)
            except ValueError:pass
            else:raise AssertionError('identity or digest validation skipped')
    print(rank, len(b), metrics['step'], 'regular and activated adapters passed')
