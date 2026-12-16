"""Choose four of eight outer experts before reading any of their weights."""
from contextlib import contextmanager
from itertools import combinations
from pathlib import Path
from time import perf_counter as now
from hashlib import sha256
import sys
import torch as t

from mask import HERE, Resident, attach, check, emit, raw, rows, runtime, sha
from mediation import TRACE
from programs import bind, experts, unpack
from width import blend, memory
from width_plan import BASE

SLOTS=(*range(6),*range(42,48))
CHOICE=t.tensor(list(combinations(range(8),4)))
REJECT=t.ones(70,8).scatter_(1,CHOICE,0.)


def extract(n,sgn,energy):
    # Twelve observations toward the layer's pooled second moment. Unitless
    # values suffice because comparisons only involve one layer at a time.
    q=energy.sum(1,True)/n.sum(1,True)
    d=n+12
    mu=sgn/d
    var=((energy+12*q)/d-mu.square()).clamp_min(0)
    check(bool(t.isfinite(var).all()) and bool((q>0).all()),'sensitivity')
    codes=(16*t.stack((mu,var.sqrt()),-1)/q.sqrt()[:,:,None]).round().clamp(-127,127).to(t.int8)
    codes[:,:,1].clamp_min_(1)
    buf=b'S15Prc01'+codes.numpy().tobytes()
    return buf+sha256(buf).digest()


def decode(b):
    check(len(b)==3112 and b[:8]==b'S15Prc01' and sha256(b[:-32]).digest()==b[-32:],'price packet')
    w=t.frombuffer(bytearray(b[8:-32]),dtype=t.int8).float().view(12,128,2)
    check(bool((w[:,:,1]>0).all()),'deviation')
    return w


def keep(arm,p,table):
    if arm=='first':
        return CHOICE[0].expand(len(p),4)
    if arm=='mass':
        return t.argsort(p,dim=1,stable=True,descending=True)[:,:4].sort(1).values
    if arm=='flat':
        mu,sigma=t.zeros_like(p),t.ones_like(p)
    else:
        mu,sigma=table.unbind(2)
    f=p/p.sum(1,True)
    retain=f@(1-REJECT).T
    variance=(sigma*f).square()@REJECT.T
    if arm=='individual':
        variance+=(mu*f).square()@REJECT.T
    elif arm=='joint':
        variance+=((mu*f)@REJECT.T).square()
    else:
        check(arm=='flat','unknown formula')
    score=variance/retain.square().clamp_min(1e-30)
    return CHOICE[score.argmin(1)]


class Meter:
    def __init__(self,n):
        self.alpha=t.zeros(12,n,8,requires_grad=True)
        self.log=[]

    def forward(self,layer,ids,p,y):
        check(layer==len(self.log) and len(ids)==self.alpha.size(1),'calibration order')
        self.log.append(ids)
        full=blend(p,y,8)
        return full+(self.alpha[layer,:,:,None]*(full.detach()[:,None,:]-8*y.detach())).sum(1)


@contextmanager
def hooked(run,program,arm='control',profile=None,meter=None):
    stats=dict(calls=0,positions=0,outer=0,chosen=0,replaced=0)
    s=run.serve
    def moe(model,x,w,i):
        slot=stats['calls']%48
        check(model is run.model and TRACE[slot]==i,'trace')
        stats['calls']+=1
        stats['positions']+=len(x)
        probs=t.sigmoid(x@w['mlp.gate.weight'].T)
        r=probs+w['mlp.gate.e_score_correction_bias']
        ids=r.argsort(dim=1,descending=True,stable=True)[:,:8].contiguous()
        p=probs.gather(1,ids)
        idx=None
        if slot in SLOTS:
            layer=SLOTS.index(slot)
            stats['outer']+=len(x)
            if arm!='control':
                idx=keep(arm,p,profile[layer,ids])
                stats['chosen']+=idx.numel()
                stats['replaced']+=int((idx>=4).sum())
        # CPU measures behavior. The frozen CPU primitive evaluates all eight.
        y=experts(s.api,x,w,i,ids,None)
        if idx is not None:
            p=p.gather(1,idx)
            y=y.gather(1,idx[:,:,None].expand(-1,-1,2304))
        if meter is not None and slot in SLOTS:
            return meter.forward(layer,ids,p,y)
        return blend(p,y,8)
    normal,fast=s.normal,s.faster
    with bind(run,'attention',program):
        try:
            s.normal=type('PriceFull',(normal,),dict(moe=moe))
            s.faster=type('PriceDecode',(fast,),dict(moe=moe))
            yield stats
            check(stats['calls']%48==0 and stats['outer']*4==stats['positions'],'positions')
            check(stats['chosen']==(0 if arm=='control' else stats['positions']),'budget')
        finally:
            s.normal,s.faster=normal,fast


def calibrate(run,program):
    import backprop as bp
    import target_loss as cost
    train=rows(run.tok,'train')
    check(len(train)==16,'examples')
    sums=[t.zeros(12,128,dtype=t.float64) for _ in range(3)]
    for j in range(8):
        started=now()
        tree,y,n=cost.trace(train[2*j:2*j+2])
        meter=Meter(len(tree.ids))
        with hooked(run,program,meter=meter):
            run.serve.set([],False)
            try:
                with t.enable_grad():
                    h=bp.features(run.model,tree)
                if not j:
                    emit(event='adjoint',**cost.compare(run.model,h,y))
                loss,hits,adj=cost.pass_vjp(h,run.model.d['lm_head.weight'],y)
                grad,=t.autograd.grad(h,meter.alpha,adj)
            finally:
                run.serve.clear()
        g=grad.double().flatten(1)
        idx=t.stack(meter.log).flatten(1)
        check(bool(t.isfinite(g).all()) and bool((g.abs().sum(1)>0).all()),'calibration')
        for total,x in zip(sums,[t.ones_like(g),g,g.square()],strict=True):
            total.scatter_add_(1,idx,x)
        emit(event='calibration',batch=j,loss=float(loss),hits=hits,positions=len(tree.ids),targets=n,
             gradient=sha(raw(grad.contiguous())),seconds=now()-started,peak_kib=memory())
        del h,adj,meter
    return extract(*sums)


def main(out):
    started=now()
    runtime('st15_price','train,dev-prompts,retain')
    blob=(HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(sha(blob)==BASE,'reference')
    program=unpack(blob,'attention',3)
    run=Resident(attach())
    with hooked(run,program) as stats:
        ref=run.facts()
    check(ref['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44','reference facts')
    emit(event='control',**ref,**stats,source=BASE)
    path=out/'price.bin'
    with path.open('xb') as f:
        f.write(calibrate(run,program))
    buf=path.read_bytes()
    table=decode(buf)
    run.verify('calibration',full=True)
    emit(event='program',sha=sha(buf),size=len(buf),total=len(blob)+len(buf),
         scale=table.numel()*table.element_size())
    for arm in ('first','mass','flat','individual','joint'):
        check(now()-started<35*60,'deadline')
        t0=now()
        with hooked(run,program,arm,table) as stats:
            facts=run.facts()
            emit(event='active',arm=arm,**facts)
            if facts['kept']==15:
                run.decode(rows(run.tok,'dev'),arm,out)
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,**stats,seconds=now()-t0,peak_kib=memory())
    elapsed=now()-started
    check(elapsed<35*60,'elapsed')
    emit(event='complete',seconds=elapsed,peak_kib=memory())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
