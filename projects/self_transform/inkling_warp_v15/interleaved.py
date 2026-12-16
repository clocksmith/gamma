"""Probe only alternating axes. Both diagonal blocks are immutable."""
from time import perf_counter
import resource

import torch as t
from mask import check,emit,sha,source
from common import raw
from sidecar import coefficients

K=10
SEEDS=range(151910,151930)


def principal(a):
    u,_,vh=t.linalg.svd(a.contiguous(),full_matrices=False)
    return t.linalg.qr(u[:,:K].double()).Q,t.linalg.qr(vh[:K].T.double()).Q


def energy(a):
    return float(a.double().square().sum())


def draw(n,rngs):
    return t.linalg.qr(t.stack([t.randn(n,K,generator=r,dtype=t.float64) for r in rngs])).Q


def project(g,x,r,c,gain,u,v):
    z=(u.transpose(-1,-2)@r).unsqueeze(-1)*(c@v).unsqueeze(-2)*gain
    gs=u.transpose(-1,-2)@g@v
    step=z.abs().amax(dim=(-2,-1),keepdim=True).float().clamp(min=1.e-30)/127
    resid=z-(z/step).round().clamp(-127,127)*step
    power=lambda a:a.square().sum((-2,-1))
    # With a freely chosen input-side map the response can only lie
    # in the chosen output span. The target is the full row's response.
    upper=(u.transpose(-1,-2)@r).square().sum(-1)*energy(x)*gain**2
    return t.stack([power(z),power(gs),upper,power(z)-power(resid)],-1)


def test(w,g,x,c,r,gain,rng):
    check(w.shape==g.shape==(len(r),len(c)),'shape')
    # Keep the same total denominator even where the anchor forbids writing.
    full=x.double()@c.double()
    total=[energy(r)*energy(c)*gain**2,energy(g),energy(r)*energy(full)*gain**2]
    d=[principal(w[i::2,i::2]) for i in (0,1)]
    scores=t.zeros(2+len(rng),4,dtype=t.float64)
    for i in (0,1):
        j=1-i
        target=principal(w[i::2,j::2])
        u,v=d[i][0],d[j][1]
        us=t.cat([u[None],target[0][None],draw(len(u),rng)])
        vs=t.cat([v[None],target[1][None],draw(len(v),rng)])
        scores+=project(g[i::2,j::2].double(),full,r[i::2].double(),c[j::2].double(),gain,us,vs)
    check(t.isfinite(scores).all() and (scores[:,:3]<=t.tensor(total,dtype=t.float64)*1.000001).all(),'bound')
    check((scores[:,3]<=scores[:,0]).all(),'rounding')
    return dict(total=total,measures=scores.tolist())


def probe(session,grads,inputs):
    vec,gains=coefficients(source(),False)
    rng=[t.Generator().manual_seed(seed) for seed in SEEDS]
    begin=perf_counter()
    for i,g in grads.items():
        tick=perf_counter()
        x=inputs[i]
        result=test(session.weights[i],g,x,*vec[i%4],gains[i],rng)
        emit(event='alternating',site=i,inputs=sha(raw(x)),rows=len(x),seconds=perf_counter()-tick,**result)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20,'memory')
        check(perf_counter()-begin<1800,'limit')
