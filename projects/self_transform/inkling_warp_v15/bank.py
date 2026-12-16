"""Can all of the expert weights needed after first logits stay in the GPU arena?"""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as now
import sys
import torch as t

from mask import HERE, Resident, attach, check, emit, raw, rows, runtime, sha
from bank_plan import ARMS, LIDS, choose, pack_table, parse, placement
from mediation import TRACE
from programs import bind, experts, unpack
from width import blend, memory
from width_plan import BASE


def route(probs,bias,b=None):
    r=probs+bias
    full=r.argsort(dim=1,descending=True,stable=True)[:,:8].contiguous()
    if b is None:return full
    ids=t.tensor(b)
    loc=r[:,ids].argsort(dim=1,descending=True,stable=True)[:,:8].contiguous()
    sel=ids[loc]
    sub=(sel[:,:,None]!=full[:,None,:]).all(2).long()
    return sel,loc,sub


def program(data):
    arm,banks,gains=parse(data)
    _,amount=placement(banks)
    out=[]
    for b in banks:
        count=2*(len(b) if arm=='individual' else int(arm=='pooled'))
        g=t.tensor(gains[:count],dtype=t.float32).view(-1,2) if count else t.ones(1,2)
        gains=gains[count:]
        out.append((b,g.expand(len(b),2)))
    check(not gains,'table')
    return arm,out,amount


@contextmanager
def bind_bank(run,attention,record=None,table=None):
    stats=dict(calls=0,late=0,other=0,hits=0)
    s=run.serve
    def moe(m,x,w,i):
        slot=stats['calls']%48
        check(m is run.model and TRACE[slot]==i,'trace')
        stats['calls']+=1
        active=False
        p=t.sigmoid(x@w['mlp.gate.weight'].T)
        bias=w['mlp.gate.e_score_correction_bias']
        if i in LIDS:
            k=LIDS.index(i)
            if table and hasattr(m,'history') and m.history.tree is None:
                active=True
                arm,code,_=table
                b,gain=code[k]
                ids,idx,sub=route(p,bias,b)
                stats['late']+=len(x)
                stats['hits']+=int((sub==0).sum())
                check(t.equal(ids,t.tensor(b)[idx]),'expert outside bank')
            else:stats['other']+=len(x)
        if not active:ids=route(p,bias)
        y=experts(s.api,x,w,i,ids,None)
        weights=p.gather(1,ids)
        if active:
            if arm in ('four','eight'):return blend(weights,y,4 if arm=='four' else 8)
            wgt=8*weights/weights.sum(1,keepdim=True)
            return (y*(gain[idx,sub]*wgt).unsqueeze(2)).sum(1)
        out=blend(weights,y,8)
        if record is not None and i in LIDS:
            sel=record[-1]
            record[k].append((x[sel],p[sel],ids[sel],out[sel]))
        return out
    normal,fast=s.normal,s.faster
    with bind(run,'attention',attention):
        try:
            s.normal=type('BankFull',(normal,),dict(moe=moe))
            s.faster=type('BankTail',(fast,),dict(moe=moe))
            yield stats
            check(stats['calls']%48==0 and stats['calls']>0,'visits')
        finally:
            s.normal,s.faster=normal,fast


def capture(run,attention):
    import backprop as bp
    import target_loss as cost
    data=rows(run.tok,'train')
    rec=[[] for i in LIDS]+[None]
    with bind_bank(run,attention,record=rec) as stats:
        for j in range(0,16,4):
            begin=now()
            batch=data[j:j+4]
            tree,_,n=cost.trace(batch)
            src=[]
            z=0
            for q in batch:
                stop=z+len(q['goal'])
                src.extend(tree.ends[z+1:stop])
                z=stop
            check(z==n and len(src)==n-len(batch),'labels')
            rec[-1]=t.tensor(src,dtype=t.long)
            run.serve.set([],False)
            try:bp.features(run.model,tree)
            finally:run.serve.clear()
            emit(event='capture',index=j//4,positions=len(src),seconds=now()-begin,peak=memory())
    check(stats['calls']==4*48 and not stats['late'],'recording')
    return [tuple(t.cat(col) for col in zip(*block,strict=True)) for block in rec[:-1]]


def regress(z,goal,idx,groups):
    # Account for cross terms between co-active experts. Features with the same
    # group index sum, so the pooled arm needs no second pass through the model.
    z=z.double()
    y=goal.double()
    g=z@z.mT
    v=(z@y[:,:,None]).squeeze(2)
    xx=t.zeros(groups*groups,dtype=t.float64)
    xy=t.zeros(groups,dtype=t.float64)
    xx.scatter_add_(0,(idx[:,:,None]*groups+idx[:,None,:]).flatten(),g.flatten())
    xx=xx.view(groups,groups)
    xy.scatter_add_(0,idx.flatten(),v.flatten())
    scale=0.05*xx.trace()/groups
    coeff=t.linalg.solve(xx+t.eye(groups,dtype=t.float64)*scale,xy+scale)
    check(bool(t.isfinite(coeff).all()) and float(scale)>0,'ridge')
    return coeff.clamp(-3,3).half().float()


def calibrate(run,records,banks):
    pooled=[]
    fitted=[]
    for k,i in enumerate(LIDS):
        begin=now()
        x,p,full,goal=records[k]
        w=run.model.layers[i]
        bias=w['mlp.gate.e_score_correction_bias']
        check(t.equal(full,route(p,bias)),'original')
        ids,idx,sub=route(p,bias,banks[k])
        r=p.gather(1,ids)
        y=experts(run.serve.api,x,w,i,ids,None)
        z=y*(8*r/r.sum(1,keepdim=True)).unsqueeze(2)
        a=regress(z,goal,sub,2)
        b=regress(z,goal,2*idx+sub,len(banks[k])*2)
        pooled.extend(a.tolist())
        fitted.extend(b.tolist())
        def residual(v):return float((v.double()-goal).square().sum())
        loss=[residual(blend(r,y,4)),residual(z.sum(1)),residual((z*a[sub][:,:,None]).sum(1)),
              residual((z*b[2*idx+sub][:,:,None]).sum(1))]
        emit(event='layer',layer=i,rows=len(banks[k]),positions=len(p),hits=int((sub==0).sum()),
             residual=loss,norm=float(goal.double().square().sum()),seconds=now()-begin,peak=memory())
    return [],[],pooled,fitted


def main(d):
    begin=now()
    runtime('st15_bank','train,dev-prompts,retain')
    q=(HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(sha(q)==BASE,'specialist')
    attention=unpack(q,'attention',3)
    run=Resident(attach())
    rec=capture(run,attention)
    counts=[t.bincount(ids.flatten(),minlength=128).tolist() for _,_,ids,_ in rec]
    banks=choose(counts)
    gains=calibrate(run,rec,banks)
    emit(event='allocation',steps=len(rec[0][0]),counts=counts,specialist=sha(q),
         recording=sum(x.nbytes for pack in rec for x in pack),seconds=now()-begin,peak=memory())
    del rec
    run.verify('fit',full=True)
    for arm,g in zip(ARMS,gains,strict=True):
        t0=now()
        check(t0-begin<45*60,'time')
        f=d/(arm+'.bin')
        with f.open('xb') as fp:fp.write(pack_table(arm,banks,g))
        b=f.read_bytes()
        table=program(b)
        with bind_bank(run,attention,table=table) as stats:
            facts=run.facts()
            check(facts['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44'
                  and stats['late']==0,'prefill')
            emit(event='active',arm=arm,packet=sha(b),size=len(b),resident=table[2],**facts)
            run.decode(rows(run.tok,'dev'),arm,d)
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,seconds=now()-t0,peak=memory(),**stats)
    elapsed=now()-begin
    check(elapsed<45*60,'time')
    emit(event='complete',seconds=elapsed,peak=memory())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
