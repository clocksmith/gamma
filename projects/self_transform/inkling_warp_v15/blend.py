"""Turn either effect on without replacing any other hidden states."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import perf_counter as tick
import sys
import torch as t
from mask import HERE, check, emit, sha, runtime, attach, rows, Resident
from common import raw
from programs import experts
from mediation import TRACE
from smallfit import check_inputs, ceiling
from factors import row, encode, decode, GRID, ARMS


def top(prob,bias):
    return (prob+bias).argsort(dim=1,descending=True,stable=True)[:,:8].contiguous()


@contextmanager
def bind(run,parameters):
    ds,order_gain,mix_gain=parameters
    table=t.tensor(ds)
    check(table.shape==(24,128) and table.dtype==t.float32,'table')
    state=dict(calls=0,rows=0,changed=0,different=0,replaced=0,deviation=0.)
    h=sha256()
    s=run.serve
    before=s.normal,s.faster
    check(s.public is None and not hasattr(run.model,'history'),'busy')
    def moe(model,x,w,i):
        slot=state['calls']%48
        state['calls']+=1
        check(TRACE[slot]==i and model is run.model,'execution')
        z=x@w['mlp.gate.weight'].T
        b=w['mlp.gate.e_score_correction_bias']
        p=z.sigmoid()
        initial=top(p,b)
        ids=initial
        mix=p
        if 18<=slot<42:
            delta=table[slot-18]
            if order_gain:
                ids=top((z+order_gain*delta).sigmoid(),b)
            if mix_gain:
                mix=(z+mix_gain*delta).sigmoid()
            state['rows']+=len(x)
            new=~(ids[:,:,None]==initial[:,None,:]).any(2)
            state['changed']+=int((ids!=initial).any(1).sum())
            state['different']+=int(new.any(1).sum())
            state['replaced']+=int(new.sum())
        h.update(raw(ids.to(t.uint8)))
        q=mix.gather(1,ids)
        weight=8*q/q.sum(1,keepdim=True)
        if 18<=slot<42:
            v=p.gather(1,ids)
            ref=8*v/v.sum(1,keepdim=True)
            state['deviation']+=float((weight-ref).abs().sum())/16
        y=experts(s.api,x,w,i,ids,None)
        return (y*weight.unsqueeze(2)).sum(1)
    try:
        s.normal=type('MixFull',(s.normal,),dict(moe=moe))
        s.faster=type('MixStep',(s.faster,),dict(moe=moe))
        yield state
        check(state['calls']>0 and state['calls']%48==0 and state['rows']>0,'coverage')
        state['orders']=h.hexdigest()
    finally:
        s.normal,s.faster=before
        check(not hasattr(run.model,'history'),'cache')


@t.no_grad()
def measure(run,inputs,config):
    import backprop as bp
    import target_loss as cost
    tree,y,n=cost.trace(inputs)
    with bind(run,config):
        s=run.serve
        s.set([],False)
        try:
            h=bp.features(run.model,tree)
            loss,hits,_=cost.pass_vjp(h,run.model.d['lm_head.weight'],y)
        finally:
            s.clear()
    return float(loss),hits,n


def main(out):
    begin=tick()
    runtime('st15_blend','validation,dev-prompts,retain')
    orig=(HERE/'receipts/router01_logit1.bin').read_bytes()
    rawtable=row(orig)
    emit(event='treatment',source=sha(orig),inputs=check_inputs())
    tok=attach()
    validation=rows(tok,'validation')
    dev=rows(tok,'dev')
    run=Resident(tok)
    trials=[]
    for j,(a,b) in enumerate(GRID):
        start=tick()
        blob=encode(orig,a,b)
        loss,hits,n=measure(run,validation,decode(blob))
        emit(event='select',index=j,order=a,blend=b,sha=sha(blob),loss=loss,hits=hits,
             total=n,seconds=tick()-start,peak_kib=ceiling())
        trials.append((loss,j,blob))
    best=min(trials)
    run.verify('selection',full=True)
    for arm,(a,b) in zip(ARMS,(*GRID[:3],GRID[0],GRID[best[1]]),strict=True):
        t0=tick()
        blob=orig
        if arm in ('byte','calibrated'):
            blob=encode(orig,a,b)
            file=out/(arm+'.bin')
            with file.open('xb') as f:f.write(blob)
            config=decode(file.read_bytes())
        else:
            config=(rawtable,a,b)
        with bind(run,config) as stats:
            active=run.facts()
            emit(event='active',arm=arm,order=a,blend=b,packet=sha(blob),bytes=len(blob),**active)
            run.decode(dev,arm,out)
        if arm=='both':
            check(stats['orders']=='a7a4e9d9c1fb9188bde998025fd82bd7ad4be9e04afe7b7d32fe9eb827d17fc1','replay')
        if arm=='blend':check(stats['changed']==0,'selection')
        if arm=='order':check(stats['deviation']==0,'weights')
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,seconds=tick()-t0,peak_kib=ceiling(),**stats)
        check(tick()-begin<32*60,'duration')
    emit(event='complete',count=len(ARMS),seconds=tick()-begin,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
