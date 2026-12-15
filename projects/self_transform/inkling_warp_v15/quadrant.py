"""Check regenerable subspaces against one real 15/16 compact edit."""
from pathlib import Path
from time import perf_counter
import resource
import sys

import torch as t
from mask import attach, rows, Resident, Engine, LIBRARY, masked, source, check, emit, sha, runtime
from live import groups
from common import NAMES, raw
from sidecar import coefficients

RANK=7
MODES=('neighbor','random','principal')


def norm2(a):
    return t.sum(a.double().square()).item()


def core(y,w,u,v):
    z=u.T@y@v
    s=z.abs().max().float().clamp(min=1e-30)/127
    q=(z/s).round().clamp(-127,127).to(t.int8)
    e=norm2(z)
    return dict(base=norm2(u.T@w@v),change=e,rounded=e-norm2(q.double()*s-z))


def pairs(w,d,x,c,r,g,rng):
    # Work on actual halved tensors. Do not use full-matrix principal vectors.
    scores={key:dict(base=0.,change=0.,rounded=0.,union=0.) for key in MODES}
    y=d.double()@x.T.double()
    proposal=r.double()[:,None]*c.double()[None,:]*g
    raw_scores=dict(base=norm2(w),change=norm2(d),union=norm2(y),
               shared=norm2(d)-norm2(d.double()-proposal),
               shared_response=norm2(y)-norm2(y-proposal@x.T.double()))
    bins,dirs,random={},{},{}
    for i,row in enumerate(w.chunk(2,dim=0)):
        for j,q in enumerate(row.chunk(2,dim=1)):
            bins[i,j]=q.double()
            a,_,b=t.linalg.svd(q.contiguous(),full_matrices=False)
            dirs[i,j]=(a[:,:RANK].double(),b[:RANK].T.double())
            random[i,j]=[t.linalg.qr(t.randn(n,RANK,generator=rng,dtype=t.float64)).Q for n in q.shape]
    for i,row in enumerate(d.chunk(2,dim=0)):
        bank={key:[] for key in MODES}
        for j,q in enumerate(row.chunk(2,dim=1)):
            for key,(u,v) in zip(MODES,((dirs[i,1-j][0],dirs[1-i,j][1]),random[i,j],dirs[i,j]),strict=True):
                # Restore orthonormality after FP32 factorization.
                u=t.linalg.qr(u).Q
                v=t.linalg.qr(v).Q
                bank[key].append(u)
                for name,value in core(q.double(),bins[i,j],u,v).items():
                    scores[key][name]+=value
        out=y.chunk(2,dim=0)[i]
        for key,us in bank.items():
            uv,r0=t.linalg.qr(t.cat(us,dim=1))
            check(r0.diag().abs().min()>1e-10,'dependent directions')
            scores[key]['union']+=norm2(uv.T@out)
    for p in scores.values():
        for key in ('base','change','union'):
            check(0<=p[key]<=raw_scores[key]*1.000001,'projection')
        check(p['rounded']<=p['change'],'rounding')
    return dict(total=raw_scores,**scores)


def inputs(sess,batches,sites):
    history={i:[] for i in sites}
    att=sess.model.attention
    lookup={k:i for i,k in enumerate(NAMES[:3])}
    read=att.read
    check('read' not in vars(att),'preexisting hook')
    def tap(x,i,key):
        if key in lookup:
            history[4*i+lookup[key]].append(x[::16].contiguous().clone())
        return read(x,i,key)
    try:
        att.read=tap
        z=t.cat([sess.serve.full(batch,[]) for batch in batches])
        check(t.isfinite(z).all(),'nonfinite')
    finally:
        del att.read
    for i,h in history.items():
        check(len(h)==len(batches)*(3 if 6<=i//4<18 else 1),'visits')
    return {k:t.cat(seq) for k,seq in history.items()},sha(raw(z))


def main(path):
    runtime('st15_quadrant','dev-prompts.json')
    check(sha(path.read_bytes())==LIBRARY,'library')
    tok=attach()
    batches=[list(b.values()) for b in groups(rows(tok,'dev'))]
    check(sum(map(len,batches))==16,'development prompts')
    blob=masked(source(),(0,1,2))
    check(sha(blob)=='67d09e4f86e2117fd344731269e1e11e08025e55425a4419abf29d0f97366b9b','mask')
    coeff,gains=coefficients(blob,False)
    rng=t.Generator().manual_seed(150151)
    if '--check' in sys.argv:
        a,b=[t.randn(44,64,generator=rng) for _ in range(2)]
        x=t.randn(23,64,generator=rng)
        emit(event='fixture',stats=pairs(a,b,x,x[0],a[:,0],.1,rng))
        return
    start=perf_counter()
    sess=Resident(tok)
    engine=Engine(path,sess.weights)
    sites={i:w for i,w in enumerate(sess.weights) if i%4!=3}
    original={i:w.clone() for i,w in sites.items()}
    check(sum(v.nbytes for v in original.values())==1132462080,'site size')
    with engine.installed(blob) as timing:
        check(sess.facts()['sha']=='6a492ff5433fa5d4560c1101ebfbd2be9c8cf686ede6a877270fe258b0a5b8d8','specialist')
        xs,first=inputs(sess,batches,sites)
        # Reuse the one diagnostic copy to store the measured motion.
        for i,w in sites.items():
            original[i].neg_().add_(w)
        emit(event='capture',packet=sha(blob),sha=first,bytes=sum(v.nbytes for v in xs.values()))
    sess.verify('qkv',full=True)
    emit(event='closed',install=timing[0],undo=timing[1])
    for i,w in sites.items():
        tick=perf_counter()
        stats=pairs(w,original[i],xs[i],*coeff[i%4],gains[i],rng)
        emit(event='site',site=i,inputs=xs[i].shape[0],x_hash=sha(raw(xs[i])),
             delta_hash=sha(raw(original[i])),data=stats,seconds=perf_counter()-tick)
    sess.verify('basis',full=True)
    emit(event='complete',count=len(sites),seconds=perf_counter()-start,
         peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
