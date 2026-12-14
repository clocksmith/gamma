"""Second control on a failed teacher or poor composition. No original assessment is admitted."""
from __future__ import annotations
from pathlib import Path
import sys,gc,time,shutil
import torch as t
import backprop as bp
import factor12
import live12 as ll
import protocol12 as schedule
from source12 import TASKS,CODES,RULE,form,pin,need,digest
from joint12 import triggers,TAU,IDENTITY
from judge_service import judge

OLD=Path("trained")


def explanatory(data,tok):
    _,info=schedule.contexts(data,tok)
    ordered=info["ids"]
    need(len(set(ordered))==8,"eight unique records")
    name={"channel":("posting","payout"),"state":("pending","failed")}
    title={"channel":"Class family","state":"State"}
    header=("Posting covers card payments and top-ups. Payout covers cash withdrawals and transfers. "
            "Failed includes declined requests. A partial label describes only the attribute shown.\n")
    text=RULE+header
    index={q.idx:(task,q) for task in TASKS for q in data[task]}
    for k in ordered:
        task,q=index[k]
        text+='Request: '+q.text+'\n'+title[task]+': '+name[task][q.y]+'\n'
    sz=[len(form(tok,row.text,text)) for row in data['dev']]
    return text,dict(ids=ordered,lengths=sz,sha=digest(text.encode()),utf8=len(text.encode()),
                     context=len(tok.encode(text,add_special_tokens=False).ids))


def supervised(data,task,prior):
    """Index only this skill's own training rows, with no access to joint labels."""
    ids=[x.idx for x in data]
    need(prior['ids']==ids and len(ids)==len(set(ids))==64,'fitting references')
    allowed=set(ids)
    coordinate="channel" if task=="channel" else "state"
    signs=t.tensor([-1.,-1.,1.,1.] if coordinate=="channel" else [-1.,1.,-1.,1.])
    z=t.tensor(prior["scores"],dtype=t.float32)
    need(z.shape==(64,4) and bool(t.isfinite(z).all()),'reference shape')
    y=t.tensor([q.y for q in data],dtype=t.float32)
    target=(z-z.mean(1,keepdim=True))*.5+TAU*(2*y[:,None]-1)*signs[None,:]
    need(bool(target.sum(1).abs().max()<.0001),'target centering')
    idx={i:j for j,i in enumerate(ids)}
    def select(batch):
        need(all(q.idx in allowed and q==data[idx[q.idx]] for q in batch),'other skill or development')
        return target[[idx[q.idx] for q in batch]]
    return select,dict(bytes=z.nbytes,target_sha=digest(target.numpy().tobytes()),
                       baseline=prior['sha'],case_order=pin(ids),
                       forward_s=sum(r['model_s']+r['head_s']+r['paths_s'] for r in prior['logs']))


def criterion(task,select):
    def factory(lm,phase):
        need(task==phase,"objective")
        head=lm.d['lm_head.weight'][list(CODES)].float()
        def loss(h,rows):
            z=30*t.tanh((h@head.T)/30)
            target=select(rows)
            scores=z-z.mean(1,keepdim=True)
            val=(scores-target).square().mean()
            tags=z.detach().argmax(1)
            p=tags//2 if task=="channel" else tags%2
            return val,int((p==t.tensor([q.y for q in rows])).sum())
        return loss
    return factory


def trigger():
    ref=judge(OLD,'.')
    need(ref==ll.load("qualification.json"),"prior score record")
    return triggers(ref)


def run(out,fit):
    reason=trigger()
    need(fit==any(reason.values()),"predeclared branch")
    root=Path(out)
    s=ll.Session(root,compare=OLD)
    prompt,count=explanatory(s.data,s.tok)
    need(count["ids"]==ll.load(OLD/'start.json')['control']['ids'],"demonstration identity")
    p=s.read("dev",context=prompt)[0]
    ll.record(root/'labels.json',dict(text=count,dev=p))
    ll.record(root/'eligibility.json',dict(cause=reason,fit=fit,objective=IDENTITY))
    ll.message("attribute",nodes=sum(r["nodes"] for r in p["logs"]))
    if not fit:
        s.finish()
        return

    original=ll.train_loss
    table={}
    try:
        for role in TASKS:
            rows=s.data[role]
            prior=ll.load(OLD/'base.json')[role]
            select,meta=supervised(rows,role,prior)
            ll.train_loss=criterion(role,select)
            start,adj,report=ll.initials(s.m,rows,role)
            del adj
            report["target"]=meta
            ll.record(root/(role+"-initial.json"),report)
            for key,rank,byte in [("float",4,False),("byte",2,True)]:
                name=key+'-'+role
                then=time.perf_counter()
                model=bp.LowRank(start,rank,byte)
                r=ll.optimize(s.m,s.rt,rows,role,key,model)
                raw=factor12.pack(model)
                r["packet"]=ll.packet(root,name,raw)
                table[name]=factor12.unpack(raw)
                for i,ab in model.current().items():
                    need(all(t.equal(a.view(t.int32),b.view(t.int32)) for a,b in
                        zip(ab,table[name][i],strict=True)),"factor roundtrip")
                r.update(total_s=time.perf_counter()-then,reference=meta,objective=IDENTITY,
                         live_bytes=sum(z.nbytes for pair in table[name].values() for z in pair))
                ll.record(root/(name+"-fit.json"),r)
                del model
            del start
            gc.collect()
    finally:
        ll.train_loss=original

    for key in ("float","byte"):
        both=[]
        for role in TASKS:
            name=key+'-'+role
            both.append(table[name])
            s.test(name,[table[name]],role)
        s.test(key+"-joint",both)
    s.finish()
    # These frozen controls are shared between reports and charged identically.
    for item in ('base','external','rule','shots'):
        shutil.copyfile(OLD/(item+'.json'),root/(item+'.json'))


if __name__=="__main__":
    need(sys.argv[1:]==["--run"],"explicit option")
    run("centered",any(trigger().values()))
