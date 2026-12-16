"""Disjoint-site refits, selection-only learning and early-exit rivals on one Inkling."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import math
import random
import resource
import sys
from time import perf_counter as tick

import torch as t

from mask import OLD, check, sha, emit, runtime, attach, rows, Resident
from programs import Fit, bind, unpack, quantized
from shortcut import schedule
from common import raw


def digest(weights):
    h=sha256()
    for w in weights:
        h.update(raw(w))
    return h.hexdigest()

SEEDS=(151901,151902,151903)
PLANS={
    'breadth':['attention1','attention2','attention3','gate1','middlekv1','down1'],
    'router':['bias1','bias2','bias3','logit1'],
    'ordinary':['base2','shots2'],
    'exitrefit':['refit2'],
}
MINUTES={'breadth':210,'router':165,'ordinary':23,'exitrefit':34}


def ceiling():
    kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    check(kib<52*2**20,'memory')
    return kib


def check_inputs():
    # Use the original fitting strings and the public dev prompts only.
    required={'train-prompts.json','train-answers.json','validation-prompts.json',
              'validation-answers.json','dev-prompts.json'}
    hashes={}
    for line in (OLD/'TASKS.sha256').read_text().splitlines():
        h,name=line.split()
        if name in required:
            check(sha((OLD.parent/'data'/name).read_bytes())==h,'changed inputs')
            hashes[name]=h
    check(required==set(hashes),'task manifest')
    return hashes


def ordered(train,epoch,seed):
    import target_loss as cost
    b=[r for pair in cost.order(train,epoch,2) for r in pair]
    if seed!=SEEDS[0]:
        random.Random(31*seed+epoch).shuffle(b)
    return [b[i:i+2] for i in range(0,len(b),2)]


def graph(session,passes):
    return schedule(session,'twice') if passes==2 else nullcontext()


def run_batch(session,fit,batch,arm,step,update,root):
    import backprop as bp
    import target_loss as cost
    from run import model
    model.guard(32)
    start=tick()
    tree,y,n=cost.trace(batch)
    m=session.model
    fit.opt.zero_grad(set_to_none=True)
    blob=fit.blob()
    data=fit.training(blob) if update else unpack(blob,fit.kind,fit.passes)
    tau=.025*(.2**((step-1)/15)) if update else None
    audit=None
    stats={}
    with graph(session,fit.passes),bind(session,fit.kind,data,tau,passes=fit.passes):
        session.serve.set([],False)
        try:
            with t.set_grad_enabled(update):
                h=bp.features(m,tree)
            if step==1:
                audit=cost.compare(m,h,y)
            loss,hits,adj=cost.pass_vjp(h,m.d['lm_head.weight'],y)
            if update:
                t.autograd.backward(h,adj)
                stats=fit.update()
            del h,adj
        finally:
            session.serve.clear()
    check(digest(session.weights)==root and math.isfinite(float(loss)),'drift or nonfinite')
    emit(event='update' if update else 'validation',arm=arm,step=step,loss=float(loss),
         hits=hits,tokens=n,packet=sha(blob),seconds=tick()-start,peak_kib=ceiling(),
         adjoint_check=audit,original=root,**stats)
    return float(loss),step,blob


def learn(session,arm,train,val,root):
    warm=arm=='refit2'
    kind='attention' if warm else arm[:-1]
    seed=SEEDS[0] if warm else SEEDS[int(arm[-1])-1]
    fit=Fit(session,kind,seed,warm)
    blob=fit.blob()
    if not warm:
        with bind(session,kind,unpack(blob,kind,3)):
            check(t.equal(session.probe(),session.ref),'zero treatment logits')
    emit(event='initialize',arm=arm,seed=seed,kind=kind,initial=sha(blob),bytes=len(blob),
         passes=fit.passes,neutral=not warm)
    saved=[]
    for epoch in (1,2):
        for j,b in enumerate(ordered(train,epoch,seed),1):
            run_batch(session,fit,b,arm,8*(epoch-1)+j,True,root)
        saved.append(run_batch(session,fit,val,arm,8*epoch,False,root))
    loss,step,best=min(saved)
    emit(event='selected',arm=arm,loss=loss,step=step,packet=sha(best),bytes=len(best))
    return kind,best,fit.passes


def evaluate(session,out,arm,kind,blob,passes,start):
    path=out/(arm+'.bin')
    if blob:
        with path.open('xb') as f:
            f.write(blob)
        check(path.read_bytes()==blob,'program replay')
    dev=rows(session.tok,'dev',shots=arm=='shots2')
    check(len(dev)==16,'questions')
    routes=sha256()
    calls=0
    def trace(slot,ids):
        nonlocal calls
        check(slot==calls%48,'visit')
        routes.update(raw(ids.to(t.uint8)))
        calls+=1
    elapsed=tick()
    extra=0
    with graph(session,passes):
        if blob:
            values=unpack(path.read_bytes(),kind,passes)
            # Shared factors are referenced at multiple sites.
            unique={q.data_ptr():q.nbytes for entry in values.values() for q in
                    (entry if isinstance(entry,tuple) else (entry,))}
            extra=sum(unique.values())
            hook=bind(session,kind,values,trace=trace,passes=passes)
        else:
            hook=nullcontext()
        with hook:
            setup=tick()-elapsed
            facts=session.facts()
            emit(event='active',arm=arm,kind=kind,passes=passes,sha_packet=sha(blob),bytes=len(blob),
                 tensor_bytes=extra,setup_s=setup,**facts)
            session.decode(dev,arm,out)
            end=tick()
    undo=tick()-end
    session.verify(arm,full=True)
    emit(event='closed',arm=arm,elapsed=tick()-start,undo_s=undo,verify_s=tick()-end-undo,
         calls=calls,orders=routes.hexdigest() if calls else None,peak_kib=ceiling())


def main(out,phase,names):
    allowed=PLANS[phase]
    names=names or allowed
    check(set(names)<=set(allowed) and len(set(names))==len(names),'arms')
    runtime('st15_'+phase,'train,validation,dev-prompts,retain')
    start=tick()
    emit(event='study',phase=phase,arms=names,inputs=check_inputs())
    tok=attach()
    train,val=rows(tok,'train'),rows(tok,'validation')
    check(len(train)==16 and len(val)==4,'inputs')
    session=Resident(tok)
    root=digest(session.weights)
    n=0
    for arm in names:
        begin=tick()
        if phase=='ordinary':
            evaluate(session,out,arm,'prompt' if arm=='shots2' else 'plain',b'',2,begin)
        else:
            kind,blob,passes=learn(session,arm,train,val,root)
            evaluate(session,out,arm,kind,blob,passes,begin)
            if kind=='bias':
                evaluate(session,out,'int'+arm,'intbias',quantized(blob),3,tick())
                n+=1
                if arm=='bias1':
                    evaluate(session,out,'repeat1',kind,blob,3,tick())
                    n+=1
        n+=1
        check(tick()-start<60*MINUTES[phase],'duration')
    emit(event='complete',count=n,seconds=tick()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2],sys.argv[3:])
