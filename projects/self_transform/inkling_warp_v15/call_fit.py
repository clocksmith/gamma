"""Factorial comparison using one set of terminal states on the unedited model."""
from pathlib import Path
from time import perf_counter as now
import math
import sys
import torch as t
from mask import check,emit,sha,runtime,attach,Resident
from common import raw
from calls import orders
from desk_serve import INPUTS,load
from desks import DESKS,key
from smallfit import ceiling
from tape import precompute
from call_language import Language
from call_head import bucket,objective,step,MODES,DIM,R,pack,unpack

SEED=151942


def capture(s,language,tasks,start):
    lookup={r['case']:d for d,x in tasks.items() for r in x['fit']+x['val']['catalog']}
    groups=orders(tasks)
    emit(event='input',input=INPUTS,order=key(list(groups)),schema=sha(language.schema),seed=SEED)
    answer=[]
    for name,group in zip(('train','validation'),groups,strict=True):
        bank=[]
        for j,b in enumerate(group):
            then=now()
            d,={lookup[r['case']] for r in b}
            states,y=precompute(s,b)
            h=states[:,0].contiguous()
            data=bucket(language,d,b,h,y)
            bank.append(data)
            emit(event='features',split=name,index=j,desk=d,positions=len(y),decisions=len(data[0]),
                 copy=int(data[-1].sum()),features=sha(raw(h)),target=sha(raw(y)),
                 bytes=sum(z.nbytes for z in data),seconds=now()-then,peak_kib=ceiling())
            check(now()-start<70*60,'capture timeout')
        answer.append(bank)
    return answer


def assess(validation,params,head):
    total=hits=n=copies=copy_hits=0
    for b in validation:
        loss,k,m,q,z=objective(b,params,head,1)
        total+=float(loss)*m
        hits+=k
        n+=m
        copies+=z
        copy_hits+=q
    check(n==422 and copies==143 and math.isfinite(total),'validation')
    return dict(loss=total/n,hits=hits,n=n,copy_hits=copy_hits,copy=copies)


def fit(m,schema,mode,train,val):
    start=now()
    count,strength=MODES[mode]
    gen=t.Generator().manual_seed(SEED)
    u=(t.randn(R,DIM,generator=gen)*32).round().clamp(-127,127)
    w=t.zeros_like(u)
    g=t.zeros(count,R,R)
    g[0]=t.eye(R)
    params=[z.requires_grad_() for z in (u,w,g)]
    opt=t.optim.Adam([dict(params=[u,w],lr=1.),dict(params=[g],lr=.04)],eps=1.e-9)
    bits=pack(schema,mode,params)
    x,keys=val[0][:2]
    head=m.d['lm_head.weight']
    check(not head.requires_grad and t.equal(step(x,unpack(schema,mode,bits),keys),x),'zero')
    best=None
    for epoch in range(1,9):
        weight_loss=n=hits=0
        for j in t.randperm(len(train),generator=gen).tolist():
            b=train[j]
            opt.zero_grad(set_to_none=True)
            with t.enable_grad():
                wire=unpack(schema,mode,pack(schema,mode,params))
                straight=tuple(live+(saved-live).detach() for live,saved in zip(params,wire,strict=True))
                loss,k,num,_,_=objective(b,straight,head,strength)
                loss.backward()
            check(math.isfinite(float(loss.detach())),'finite')
            t.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
            opt.step()
            u.clamp_(-127,127)
            w.clamp_(-127,127)
            g.clamp_(-4,4)
            hits+=k
            n+=num
            weight_loss+=float(loss.detach())
        check(n==1277,'coverage')
        bits=pack(schema,mode,params)
        saved=unpack(schema,mode,bits)
        stats=assess(val,saved,head)
        emit(event='trial',arm=mode,epoch=epoch,packet=sha(bits),train_hits=hits,train=n,
             mean_batch_loss=weight_loss/len(train),**stats)
        option=stats['loss'],epoch,bits
        if best is None or option<best:best=option
    score,index,b=best
    saved=unpack(schema,mode,b)
    objective(val[0],saved,head,1,m.logits)
    z=step(x,saved,keys)
    check(t.equal(z,t.cat([step(h[None],saved,k[None]) for h,k in zip(x,keys,strict=True)])),'single')
    emit(event='selected',arm=mode,packet=sha(b),nbytes=len(b),epoch=index,loss=score,
         seconds=now()-start,peak_kib=ceiling())
    return b


def main(source,out):
    runtime('st15_call_states','desks.json:fit,val-catalog,retain')
    start=now()
    tasks=load(source)
    s=Resident(attach())
    lang=Language(s.tok,tasks)
    train,val=capture(s,lang,tasks,start)
    head=s.model.d['lm_head.weight']
    objective(train[0],None,head,1,s.model.logits)
    emit(event='uncorrected',**assess(val,None,head))
    s.verify('capture',full=True)
    for mode in MODES:
        b=fit(s.model,lang.schema,mode,train,val)
        path=out/(mode+'.bin')
        with path.open('xb') as f:f.write(b)
        check(path.read_bytes()==b and now()-start<80*60,'stored')
    s.verify('selection',full=True)
    emit(event='complete',seconds=now()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(*[Path(x).resolve() for x in sys.argv[1:]])
