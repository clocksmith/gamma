"""One complete 24-layer support for all 48 visits, with no copies of experts."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as now
import sys
import numpy as np
import torch as t
from mask import HERE,Resident,attach,check,emit,runtime,sha,rows
from mediation import TRACE
from programs import bind,experts,unpack
from resident_plan import ARMS,UNIT,UNITS,build,packet,unpack as recover
from width import blend,memory
from width_plan import BASE


def rank(ids,shares):
    check(ids.ndim==2 and ids.shape[1]==8 and ids.shape==shares.shape and
          ids.min()>=0 and ids.max()<128 and np.isfinite(shares).all() and
          (shares>=0).all() and np.max(np.abs(shares.sum(1)-1))<1e-8,'observations')
    flat=ids.ravel()
    def ordered(scores):
        idx=np.argsort(-scores,kind='stable')
        return dict(order=idx.tolist(),gain=scores[idx].tolist())
    count=ordered(np.bincount(flat,minlength=128))
    energy=ordered(np.bincount(flat,weights=shares.ravel(),minlength=128))
    order=[]
    gain=[]
    total=np.full((len(ids),1),.125,dtype=np.float64)
    scaled=shares.astype(np.float64)
    for _ in range(128):
        add=np.log1p(scaled/total)
        value=np.bincount(flat,weights=add.ravel(),minlength=128)
        value[order]=-1
        e=int(value.argmax())
        order.append(e)
        gain.append(float(value[e]))
        total+=(scaled*(ids==e)).sum(1,keepdims=True)
    check(np.max(np.abs(total-1.125))<1e-8 and abs(sum(gain)-np.log(9)*len(ids))<1e-7,'saturation')
    return dict(visits=count,energy=energy,cover=dict(gain=gain,order=order))


@contextmanager
def intervene(run,attention,record=None,chosen=None,tail=False):
    meter=dict(calls=0,rows=0,decode_rows=0,restricted=0,kept=0)
    serve=run.serve
    original=serve.normal,serve.faster
    ids_per_layer=[t.tensor(row,dtype=t.long) for row in chosen] if chosen else None
    def moe(m,x,w,i):
        check(TRACE[meter['calls']%48]==i and m is run.model,'trace')
        meter['calls']+=1
        meter['rows']+=len(x)
        later=hasattr(m,'history') and m.history.tree is None
        if later:meter['decode_rows']+=len(x)
        p=t.sigmoid(x@w['mlp.gate.weight'].T)
        r=p+w['mlp.gate.e_score_correction_bias']
        ids=r.argsort(dim=1,stable=True,descending=True)[:,:8].contiguous()
        if ids_per_layer is not None and (not tail or later):
            keep=ids_per_layer[i]
            pick=keep[r[:,keep].argsort(dim=1,stable=True,descending=True)[:,:8]].contiguous()
            meter['kept']+=int((ids[:,:,None]==pick[:,None,:]).any(2).sum())
            meter['restricted']+=len(x)
            ids=pick
        s=p.gather(1,ids)
        y=experts(serve.api,x,w,i,ids,None)
        if record is not None:
            energy=s.double().square()*y.double().square().sum(-1)
            record[i].append((ids,energy/energy.sum(1,keepdim=True)))
        return blend(s,y,8)
    with bind(run,'attention',attention):
        try:
            serve.normal=type('RestrictedFull',(original[0],),dict(moe=moe))
            serve.faster=type('RestrictedTail',(original[1],),dict(moe=moe))
            yield meter
            check(meter['calls'] and not meter['calls']%48,'visit count')
            check(meter['restricted']==(meter['decode_rows' if tail else 'rows'] if chosen else 0),'residency')
        finally:
            serve.normal,serve.faster=original


def collect(run,attention):
    import backprop as bp
    import target_loss as cost
    train=rows(run.tok,'train')
    records=[[] for _ in range(24)]
    nodes=0
    with intervene(run,attention,record=records) as meter:
        for j in range(0,16,4):
            begin=now()
            tree,_,n=cost.trace(train[j:j+4])
            run.serve.set([],False)
            try:bp.features(run.model,tree)
            finally:run.serve.clear()
            nodes+=len(tree.ids)
            emit(event='capture',index=j//4,nodes=len(tree.ids),targets=n,seconds=now()-begin,peak=memory())
    check(meter['rows']==48*nodes and not meter['decode_rows'],'calibration')
    plan=[]
    for i,blocks in enumerate(records):
        ids,weights=[t.cat(v).numpy() for v in zip(*blocks,strict=True)]
        check(len(ids)==nodes*TRACE.count(i),'visit count')
        plan.append(rank(ids,weights))
    return plan


def main(out):
    start=now()
    runtime('st15_resident','train,dev-prompts,retain')
    q=(HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(sha(q)==BASE,'attention')
    attention=unpack(q,'attention',3)
    run=Resident(attach())
    with intervene(run,attention):control=run.facts()
    check(control['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44','control')
    gather=now()
    plan=collect(run,attention)
    emit(event='plan',attention=sha(q),rankings=plan,expert_bytes=UNIT*UNITS,seconds=now()-gather,**control)
    run.verify('plan',full=True)
    for kind in ARMS:
        f=out/(kind+'.bin')
        with f.open('xb') as fp:fp.write(packet(build(kind,plan)))
        for tail in [False,True]:
            begin=now()
            check(begin-start<45*60,'time')
            arm=('tail' if tail else 'whole')+kind
            data=f.read_bytes()
            support=recover(data)
            with intervene(run,attention,chosen=support,tail=tail) as m:
                a=run.facts()
                if tail:check(a==control,'prompt')
                emit(event='active',arm=arm,packet=sha(data),**a)
                if a['kept']==15:
                    run.decode(rows(run.tok,'dev'),arm,out)
            run.verify(arm,full=True)
            emit(event='closed',arm=arm,**m,seconds=now()-begin,peak=memory())
    elapsed=now()-start
    check(elapsed<45*60,'elapsed')
    emit(event='complete',seconds=elapsed,peak=memory())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
