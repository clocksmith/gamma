"""What can be removed if every recurrent transition is kept? CPU quality only."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as now
import resource
import sys
import torch as t
from mask import attach, check, runtime, emit, rows, Resident, sha, HERE
from common import raw
from mediation import TRACE
from programs import bind, experts, unpack
from width_plan import ARMS, WIDTHS, BASE, all_plans, encode, decode


def memory():
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    check(peak<52*2**20,'resident ceiling')
    return peak


def blend(p,y,width,unbiased=False):
    if width!=8:
        if unbiased:
            idx=t.argsort(p,dim=1,descending=True,stable=True)[:,:width].sort(1).values
            p=p.gather(1,idx)
            y=y.gather(1,idx.unsqueeze(2).expand(-1,-1,y.shape[2]))
        else:
            p,y=p[:,:width],y[:,:width]
    p=8*p/p.sum(1,keepdim=True)
    return (y*p.unsqueeze(2)).sum(1)


class Probe:
    def __init__(self,n):
        self.a=t.zeros((48,n,2),requires_grad=True)
        self.mass=t.zeros((48,2),dtype=t.float64)
        self.error=t.zeros_like(self.mass)

    def test(self,slot,p,y):
        base=blend(p,y,8)
        with t.no_grad():
            delta=t.stack([blend(p,y,k)-base for k in WIDTHS[:2]],1)
            self.mass[slot]=t.stack([(p[:,k:].sum(1)/p.sum(1)).mean() for k in WIDTHS[:2]])
            self.error[slot]=delta.square().sum((0,2))/base.square().sum().clamp_min(1e-12)
        check(len(p)==self.a.size(1),'sequence width')
        return base+(self.a[slot].unsqueeze(2)*delta).sum(1)


@contextmanager
def active(run,program,choice=None,probe=None):
    """The pinned CPU operator reads groups of eight. Mask after the packed projection."""
    serve=run.serve
    width,mode=decode(choice) if choice else ([8]*48,False)
    stats={'calls':0,'positions':0,'selected':0}
    def replace(model,x,w,i):
        slot=stats['calls']%48
        check(TRACE[slot]==i and model is run.model,'order')
        stats['calls']+=1
        stats['positions']+=len(x)
        stats['selected']+=len(x)*width[slot]
        s=t.sigmoid(x@w['mlp.gate.weight'].T)
        ids=t.argsort(s+w['mlp.gate.e_score_correction_bias'],descending=True,stable=True)[:,:8].contiguous()
        p=s.gather(1,ids)
        y=experts(serve.api,x,w,i,ids,None)
        if probe is not None:
            return probe.test(slot,p,y)
        return blend(p,y,width[slot],mode)
    normal,fast=serve.normal,serve.faster
    with bind(run,'attention',program):
        try:
            serve.normal=type('WidthAll',(normal,),dict(moe=replace))
            serve.faster=type('WidthIncremental',(fast,),dict(moe=replace))
            yield stats
            check(stats['calls'] and stats['calls']%48==0,'partial step')
            check(stats['selected']==stats['positions']*(6 if choice else 8),'budget')
        finally:
            serve.normal,serve.faster=normal,fast


def calibrate(run,program):
    import backprop as bp
    import target_loss as cost
    train=rows(run.tok,'train')
    check(len(train)==16,'training rows')
    metrics={key:[] for key in ('mass','error','sensitivity')}
    for j in range(0,16,2):
        start=now()
        tree,y,n=cost.trace(train[j:j+2])
        probe=Probe(len(tree.ids))
        with active(run,program,probe=probe):
            run.serve.set([],False)
            try:
                with t.enable_grad():
                    h=bp.features(run.model,tree)
                if not j:
                    emit(event='adjoint',**cost.compare(run.model,h,y))
                loss,hits,adj=cost.pass_vjp(h,run.model.d['lm_head.weight'],y)
                grad,=t.autograd.grad(h,probe.a,adj)
            finally:
                run.serve.clear()
        check(bool(t.isfinite(grad).all()) and bool(grad.abs().sum()>0),'missing gradient')
        metrics['sensitivity'].append(grad.abs().sum(1).double())
        metrics['mass'].append(probe.mass)
        metrics['error'].append(probe.error)
        emit(event='calibration',batch=j//2,loss=float(loss),positions=len(tree.ids),tokens=n,hits=hits,
             gradient=sha(raw(grad.contiguous())),seconds=now()-start,peak_kib=memory())
        del h,grad,probe,adj
    return {key:t.stack(arr).mean(0).tolist() for key,arr in metrics.items()}


def main(out):
    started=now()
    runtime('st15_width','train,dev-prompts,retain')
    blob=(HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(sha(blob)==BASE,'short program')
    program=unpack(blob,'attention',3)
    tok=attach()
    run=Resident(tok)
    with active(run,program) as stats:
        full=run.facts()
    check(full['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44','unmodified replay')
    emit(event='control',**stats,**full)
    scores=calibrate(run,program)
    plans=all_plans(scores)
    run.verify('calibration',full=True)
    emit(event='plans',cost=scores,plans=plans,reference=sha(blob))
    seen={}
    for arm in ARMS:
        check(now()-started<45*60,'elapsed')
        data=encode(plans[arm],arm=='unbiased')
        if data in seen:
            emit(event='same',arm=arm,as_arm=seen[data])
            continue
        seen[data]=arm
        t0=now()
        with active(run,program,data) as stats:
            facts=run.facts()
            emit(event='active',arm=arm,digest=sha(data),packet=len(data),**facts)
            if facts['kept']==15:
                run.decode(rows(tok,'dev'),arm,out)
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,peak_kib=memory(),seconds=now()-t0,**stats)
    elapsed=now()-started
    check(elapsed<45*60,'deadline')
    emit(event='complete',seconds=elapsed,peak_kib=memory(),unique=len(seen))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
