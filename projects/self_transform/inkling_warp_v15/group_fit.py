"""64 equally budgeted updates with ordinary or expected four-draw feedback."""
from pathlib import Path
from time import perf_counter as now
import json
import sys
import torch as t

from call_language import BAR,END,Language,trace
from call_head import pack,unpack,step,objective
from call_fit import capture
from calls import orders
from desks import key
from desk_serve import load
from group_credit import verify,credit
from mask import Resident,runtime,attach,check,emit,sha
from smallfit import ceiling

MODES=('plain','focused')
RULES=('token','whole','stair')
SEED=152009


def groups(tasks,lang):
    lookup={r['case']:d for d,x in tasks.items() for r in x['fit']+x['val']['catalog']}
    def levels(r):
        slots=[]
        x=0
        for y,(_,ids,_) in zip(r['goal'],trace(lang,lookup[r['case']],r),strict=True):
            check(y in ids,'reachable')
            x+=int(len(ids)>1)
            if y in (BAR,END):slots.append(x)
        check(slots[0]>0 and 2<=len(slots)<=5 and x==slots[-1],'separators')
        return slots
    return tuple([[levels(r) for r in batch] for batch in order] for order in orders(tasks))


def scores(b,params,head):
    h,state,ids,y,_=b
    z=step(h,params,state)
    vocab=head[ids.clamp(min=0)].float()
    raw=30*t.tanh((vocab*z[:,None]).sum(-1)/30)
    raw=raw.masked_fill(ids<0,-t.inf)
    hits=(raw.argmax(dim=1)==y)
    lp=raw.double().log_softmax(1).gather(1,y[:,None]).flatten()
    check(t.isfinite(lp).all() and (lp<=0).all(),'probability')
    return lp,hits


def evaluate(data,cuts,params,head):
    n=decisions=hits=passed=0
    logloss=success=whole=stair=0.
    for b,groups in zip(data,cuts,strict=True):
        lp,h=scores(b,params,head)
        decisions+=len(lp)
        hits+=int(h.sum())
        logloss-=float(lp.sum())
        k=0
        for ends in groups:
            u=lp[k:k+ends[-1]]
            _,prob,rate=credit(u,[ends[-1]])
            _,p,other=credit(u,ends)
            check(prob==p,'success')
            success+=prob
            whole+=rate
            stair+=other
            passed+=int(h[k:k+len(u)].all())
            n+=1
            k+=len(u)
        check(k==len(lp),'offset')
    return dict(n=n,decisions=decisions,hits=hits,greedy=passed,exact_mass=success,
                mixed=whole/n,partial=stair/n,loss=logloss/decisions)


def training_step(mode,schema,b,cuts,params,head,rule):
    wire=unpack(schema,mode,pack(schema,mode,params))
    fwd=tuple(x+(y-x).detach() for x,y in zip(params,wire,strict=True))
    lp,_=scores(b,fwd,head)
    if rule=='token':return -lp.mean()
    total=[]
    start=0
    for ends in cuts:
        seq=lp[start:start+ends[-1]]
        reward=ends if rule=='stair' else [ends[-1]]
        total.append(credit(seq,reward)[0])
        start+=ends[-1]
    check(start==len(lp),'groups')
    return t.stack(total).mean()


def refine(mode,rule,initial,schema,head,batches,cuts,steps):
    u,w,g=params=tuple(x.clone().detach().requires_grad_() for x in unpack(schema,mode,initial))
    opt=t.optim.Adam([dict(params=[u,w],lr=.5),dict(params=[g],lr=.02)],eps=1.e-9)
    sizes=[]
    for j in steps:
        opt.zero_grad(set_to_none=True)
        with t.enable_grad():
            value=training_step(mode,schema,batches[j],cuts[j],params,head,rule)
            value.backward()
        sizes.append(float(t.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)))
        opt.step()
        u.clamp_(-127,127)
        w.clamp_(-127,127)
        g.clamp_(-4,4)
    check(len(sizes)==64 and min(sizes)>=0 and max(sizes)>0,'updates')
    return pack(schema,mode,params),sizes


def main(source,initial,book,out):
    runtime('st15_call_credit','desks.json:fit,val-catalog,retain')
    with t.enable_grad():
        test=verify()
    start=now()
    s=Resident(attach())
    tasks=load(source)
    lang=Language(s.tok,tasks)
    check(sha(book.read_bytes())=='60d5411b36b0660b22a10461d97d7392f9a0c91846fa38107fdc32a088755314','selection')
    train,val=capture(s,lang,tasks,start)
    tcut,vcut=groups(tasks,lang)
    ref=json.loads(book.read_bytes())
    order=t.randperm(64,generator=t.Generator().manual_seed(SEED)).tolist()
    emit(event='groups',tests=test,seed=SEED,order=key(order),initial=sha(book.read_bytes()),modes=MODES)
    head=s.model.d['lm_head.weight']
    s.verify('capture',full=True)
    for mode in MODES:
        old=(initial/(mode+'.bin')).read_bytes()
        check(sha(old)==ref[mode],'parent')
        params=unpack(lang.schema,mode,old)
        emit(event='proposed',mode=mode,packet=sha(old),train=evaluate(train,tcut,params,head),
             val=evaluate(val,vcut,params,head))
        for rule in RULES:
            then=now()
            b,norms=refine(mode,rule,old,lang.schema,head,train,tcut,order)
            path=out/(mode+'_'+rule+'.bin')
            with path.open('xb') as f:f.write(b)
            check(path.read_bytes()==b,'wire')
            p=unpack(lang.schema,mode,b)
            objective(val[0],p,head,1,s.model.logits)
            emit(event='adjusted',mode=mode,rule=rule,packet=sha(b),steps=len(norms),gradient=key(norms),
                 train=evaluate(train,tcut,p,head),val=evaluate(val,vcut,p,head),
                 seconds=now()-then,peak_kib=ceiling())
            check(now()-start<80*60,'budget')
    s.verify('final',full=True)
    emit(event='complete',seconds=now()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(*[Path(x).resolve() for x in sys.argv[1:]])
