"""Predict mask rank using only the unedited training derivative. No updates."""
from hashlib import sha256
import json
import resource
from time import perf_counter

import torch as t

from visits import FAMILIES, included
from mask import attach, rows, Resident, source, check, emit, runtime, sha
from common import raw
from sidecar import coefficients


def gradients(sess,training):
    import backprop as bp
    import target_loss as cost
    # Differentiate before adding the proposed update. A single leaf is
    # shared by every use in Inkling's physical circuit.
    m=sess.model
    w={j:z for j,z in enumerate(sess.weights) if j%4<3}
    check(len(w)==72 and all(z.grad is None and not z.requires_grad for z in w.values()),'leaves')
    mean={j:t.zeros_like(z) for j,z in w.items()}
    total=0
    from common import NAMES
    samples={k:[] for k in w}
    at=m.attention
    check('read' not in vars(at),'read hook')
    read=at.read
    def tap(x,i,name):
        if name in NAMES[:3]:
            samples[i*4+NAMES.index(name)].append(x.detach()[::16].contiguous().clone())
        return read(x,i,name)
    try:
        at.read=tap
        for z in w.values():
            z.requires_grad_(True)
        for j,b in enumerate(cost.order(training,1,width=2)):
            tree,y,n=cost.trace(b)
            tick=perf_counter()
            with t.enable_grad():
                h=bp.features(m,tree)
            if j==0:
                emit(event='audit',**cost.compare(m,h,y))
            loss,hits,adj=cost.pass_vjp(h,m.d['lm_head.weight'],y)
            g=t.autograd.grad(h,tuple(w.values()),grad_outputs=adj)
            for a,k in zip(g,w,strict=True):
                check(t.isfinite(a).all(),'gradient')
                mean[k].add_(a,alpha=n)
            total+=n
            emit(event='derivative',batch=j,n=n,loss=float(loss),hits=hits,seconds=perf_counter()-tick)
            del g,h,a
    finally:
        for z in w.values():
            z.requires_grad_(False)
        m.dist=m.conv=None
        del at.read
    check(total==sum(len(r['goal']) for r in training),'all targets')
    for z in mean.values():
        z.div_(total)
    check(all(len(v)==(24 if 6<=k//4<18 else 8) for k,v in samples.items()),'exposures')
    return mean,{k:t.cat(v) for k,v in samples.items()}


def predict(grads):
    vec,scales=coefficients(source(),False)
    effect={}
    for site,z in grads.items():
        x,y=vec[site%4]
        effect[site]=-float(y.double()@z.double()@x.double())*scales[site]
    estimate={k:sum(v*included(k,*divmod(j,4)) for j,v in effect.items()) for k in FAMILIES}
    rank=sorted(estimate,key=lambda k:(-estimate[k],k))
    return dict(rank=rank,estimate=estimate,derivative_by_site={str(k):v for k,v in effect.items()})


def main():
    runtime('st15_attribution','train')
    start=perf_counter()
    tok=attach()
    train=rows(tok,'train')
    check(len(train)==16,'count')
    sess=Resident(tok)
    g,x=gradients(sess,train)
    data=predict(g)
    record=json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
    emit(event='prediction',**data,sha=sha256(record).hexdigest(),packet=sha(source()),
         grads={j:sha(raw(a.contiguous())) for j,a in g.items()},bytes=sum(q.nbytes for q in g.values()))
    sess.verify('rank',full=True)
    emit(event='rank_closed',seconds=perf_counter()-start)
    from interleaved import probe
    probe(sess,g,x)
    sess.verify('anchor',full=True)
    emit(event='complete',count=len(g),seconds=perf_counter()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main()
