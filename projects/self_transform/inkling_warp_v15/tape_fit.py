"""Fit once-captured, causal output programs and compare exact from-start behavior."""
import sys
from time import perf_counter as now
from pathlib import Path
import resource
import math

import torch as t
from mask import check,emit,sha,runtime,attach,Resident,rows
from common import raw
from tape import RANK,WIDTH,SIZES,adjust,precompute,pack,unpack,counterfactual,terminal


def guard(start):
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform=='darwin':peak//=1024
    check(peak<52*2**20 and now()-start<100*60,'budget')
    return peak


def fit(m,kind,train,validation,start):
    import target_loss as cost
    before=now()
    seq=t.Generator().manual_seed(151924)
    u=(t.randn(RANK,WIDTH,generator=seq)*32).round().clamp(-127,127)
    w=t.zeros_like(u)
    k=SIZES[kind]
    g=t.full((RANK,k),k**-.5)
    params=[q.requires_grad_() for q in (u,w,g)]
    opt=t.optim.Adam([dict(params=[u,w],lr=1.),dict(params=[g],lr=.04)],eps=1.e-9)
    check(t.equal(adjust(validation[0],unpack(kind,pack(kind,params))),validation[0][:,0]),'identity')
    best=None
    step=0
    head=m.d['lm_head.weight']
    for epoch in range(1,9):
        for j in t.randperm(len(train),generator=seq).tolist():
            f,y=train[j]
            opt.zero_grad(set_to_none=True)
            bits=pack(kind,params)
            eu,ew,_=unpack(kind,bits)
            with t.enable_grad():
                z=adjust(f,(u+(eu-u).detach(),w+(ew-w).detach(),g))
            if not step:
                audit=cost.compare(m,z.detach(),y)
                emit(event='adjoint',arm=kind,**audit)
            loss,hits,d=cost.pass_vjp(z.detach(),head,y)
            t.autograd.backward(z,d)
            norm=float(t.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True))
            opt.step()
            u.clamp_(-127,127)
            w.clamp_(-127,127)
            g.clamp_(-4,4)
            step+=1
            check(math.isfinite(float(loss)),'loss')
            emit(event='update',arm=kind,batch=j,step=step,loss=float(loss),hits=hits,n=len(y),
                 packet=sha(bits),norm=norm,peak_kib=guard(start))
        if epoch in (2,4,6,8):
            blob=pack(kind,params)
            v,label=validation
            h=adjust(v,unpack(kind,blob))
            loss,hits,_=cost.pass_vjp(h,head,label)
            emit(event='validation',arm=kind,step=step,packet=sha(blob),
                 loss=float(loss),hits=hits,n=len(label))
            trial=(float(loss),step,blob)
            check(math.isfinite(float(loss)),'validation')
            if best is None or trial<best:best=trial
    v,j,b=best
    emit(event='selected',arm=kind,step=j,loss=v,packet=sha(b),bytes=len(b),seconds=now()-before)
    return b


def main(out):
    runtime('st15_terminal','train,validation,dev-prompts,retain')
    start=now()
    tok=attach()
    from target_loss import order
    train=rows(tok,'train')
    valid=rows(tok,'validation')
    dev=rows(tok,'dev')
    check([len(q) for q in (train,valid,dev)]==[16,4,16],'inputs')
    s=Resident(tok)
    read=now()
    batches=[precompute(s,b) for b in order(train,0,4)]
    validation=precompute(s,valid)
    ledger=[dict(n=len(y),features=sha(raw(f)),targets=sha(raw(y)),bytes=f.nbytes+y.nbytes)
            for f,y in batches+[validation]]
    emit(event='captured',batches=ledger,seconds=now()-read,peak_kib=guard(start))
    s.verify('features',full=True)
    options={'base':None}
    for kind in SIZES:
        b=fit(s.model,kind,batches,validation,start)
        path=out/(kind+'.bin')
        with path.open('xb') as f:f.write(b)
        bits=path.read_bytes()
        check(bits==b,'program bytes')
        state=options[kind]=unpack(kind,bits)
        with terminal(s,lambda x:adjust(x,state)):
            emit(event='active',arm=kind,parameter_bytes=sum(v.nbytes for v in state),
                 **s.facts())
            s.decode(dev,kind,out)
        s.verify(kind,full=True)
        guard(start)
    profiles=counterfactual(s,[v['ids'] for v in dev[:3]],options)
    emit(event='replay',paths=len(options),states=profiles)
    s.verify('rebind',full=True)
    emit(event='complete',seconds=now()-start,peak_kib=guard(start))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
