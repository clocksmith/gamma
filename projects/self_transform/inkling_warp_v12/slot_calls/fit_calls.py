"""One unedited checkpoint and six independent recurrent fits. Never read a development answer."""
from __future__ import annotations
from pathlib import Path
import gc,json,os,sys,math
import torch as t
import torch.nn.functional as F
import backprop as bp
import group_ops as gs
import peft_session as ps
import learn_seq as ls
import target_loss as cost
import measure
import rank_factors as rf
from learn_seq import NOW,event
from run_policy import PolicyStream,SITE
from slot_data import need,pin,rep,digest,load,TK,STOP,LIMIT
from call_schedule import RANKS,read,layout,prompts

HERE=Path('slot_calls')
OUT=Path('slot-ranks')


def permitted(tokenizer):
    frozen=read(HERE/'veto.json')
    data=load(HERE/'slot-inputs.json',HERE/'input-proof.json')
    need(frozen['eligible'] and frozen['strongest']==max(v['exact'] for v in frozen['arms'].values())<64 and
         len(frozen['arms'])==12 and frozen['inputs']==pin(data),'outside veto')
    need(not any((HERE/k).exists() for k in ['slot-judge.json','fresh.json','answers.json']),'sealed')
    plan=layout(tokenizer,data)
    need(plan==read(HERE/'schedule.json') and tuple(plan['ranks'])==RANKS,'plan')
    return data,plan


def example_batch(group,meta):
    u,y,n=cost.trace(group)
    need(meta==dict(keys=[q['case'] for q in group],n=n,nodes=len(u.ids)),'batch')
    return u,y,n


def initial(m,rt,examples,plan,api):
    """Exact mean over the 3,611 target tokens, then three full SVDs."""
    begin=NOW()
    targets=sum(len(r['goal']) for r in examples)
    sums={}
    loss=0.
    logs=[]
    obj=cost.objective(m)
    for j,(row,meta) in enumerate(zip(cost.order(examples,0,8),plan['fit']['0'],strict=True)):
        api.guard(32)
        lo=NOW()
        tree,y,n=example_batch(row,meta)
        if j==0:
            h=bp.features(m,tree)
            head=cost.compare(m,h,y)
            del h
        grads,z,hits,taps=bp.full_grad(m,tree,lambda h:obj(h,y),j==0)
        if j==0:trace=taps
        loss+=z*n/targets
        if not sums:
            sums={k:g.mul_(n/targets) for k,g in grads.items()}
        else:
            for k,g in grads.items():sums[k].add_(g,alpha=n/targets)
        del grads
        ls.stable(m,rt)
        q=dict(**meta,step=j,seconds=NOW()-lo,loss=z,hits=hits)
        event('gradient',**q)
        logs.append(q)
    need(sum(r['n'] for r in logs)==targets and len(logs)==32,'initial visits')
    model_s=NOW()-begin
    setup={}
    receipts={}
    for k in rf.SITES:
        matrix=sums.pop(k)
        u,s,v=t.linalg.svd(matrix,full_matrices=False)
        need(float(s[31])>0 and bool(t.isfinite(s).all()),'spectrum')
        norm=float(m.attention.layers[k].norm())*.001
        setup[k]=(u[:,:32].clone().contiguous(),s[:32].clone(),v[:32].clone().contiguous(),norm)
        receipts[k]=dict(top=s[:32].tolist(),target=norm,total=float(s.double().norm()),
                         sha=digest(memoryview(matrix.contiguous().numpy()).cast('B')),**rf.metrics(s.double()))
        del matrix,u,s,v
    info=dict(head=head,taps=trace,batches=logs,original_nll=loss,tokens=targets,model_s=model_s,
              seconds=NOW()-begin,energy=receipts,fit=pin(examples))
    ps.record(OUT/'initial.json',info)
    event('seeded',seconds=info['seconds'],loss=loss,hash=pin(receipts))
    return setup,info


def train(m,rt,rows,r,start,plan,api):
    begin=NOW()
    tag='r'+str(r)
    event('fit-start',arm=tag)
    f=rf.initial(start,r)
    before=rf.energy(f)
    need(all(math.isclose(before[k]['norm'],start[k][3],rel_tol=3e-5) for k in rf.SITES),'equal norm')
    params=[x for k in rf.SITES for x in f[k]]
    optimizer=bp.adam(params,rf.rate(r,0))
    obj=cost.objective(m)
    history=[]
    for epoch in (1,2,3):
        for row,meta in zip(cost.order(rows,epoch,8),plan['fit'][str(epoch)],strict=True):
            api.guard(32)
            tick=NOW()
            tree,y,n=example_batch(row,meta)
            optimizer.zero_grad(set_to_none=True)
            with t.enable_grad():
                h=bp.features(m,tree,[f])
                val,hits=obj(h,y)
                val.backward()
            mag=float(t.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True,foreach=False))
            index=len(history)
            eta=rf.rate(r,index)
            optimizer.param_groups[0]['lr']=eta
            optimizer.step()
            ls.stable(m,rt)
            q=dict(**meta,epoch=epoch,step=index,loss=float(val.detach()),hits=hits,grad=mag,
                   lr=eta,seconds=NOW()-tick)
            history.append(q)
            event('update',arm=tag,**q)
            del h,val,tree
    need(len(history)==rf.N,'coverage')
    packet=ls.write(OUT,tag,rf.pack(f,r))
    loaded=rf.unpack((OUT/(tag+'.bin')).read_bytes())
    for k in rf.SITES:
        need(all(t.equal(a.view(t.int32),b.view(t.int32)) for a,b in zip(f[k],loaded[k],strict=True)),'factor parity')
    report=dict(rank=r,steps=history,start=before,end=rf.energy(loaded),packet=packet,seconds=NOW()-begin,
                active=sum(v.nbytes for pair in loaded.values() for v in pair))
    ps.record(OUT/(tag+'-fit.json'),report)
    event('frozen',arm=tag,seconds=report['seconds'],**packet)


@t.no_grad()
def diagnose(m,train,plan,api,tag,hooks):
    """Only original fitting positions. Save hashes and masks rather than generated text."""
    begin=NOW()
    logs=[]
    examples={}
    for j,(batch,meta) in enumerate(zip(cost.order(train,0,8),plan['fit']['0'],strict=True)):
        api.guard(32)
        tick=NOW()
        p,y,n=example_batch(batch,meta)
        z=m.logits(bp.features(m,p,hooks))
        need(tuple(z.shape)==(n,200058) and bool(t.isfinite(z).all()),'diagnostic')
        loss=F.cross_entropy(z,y,reduction='none')
        best=z.argmax(1)
        offset=0
        for q in batch:
            end=offset+len(q['goal'])
            correct=(best[offset:end]==y[offset:end]).tolist()
            examples[q['case']]=dict(correct=correct,nll=loss[offset:end].tolist(),predicted=pin(best[offset:end].tolist()))
            offset=end
        need(offset==n,'length')
        logs.append(dict(**meta,seconds=NOW()-tick))
        if j in (0,7,15,23,31):event('training-check',arm=tag,batch=j,elapsed=NOW()-begin)
        del z,p
    rec=dict(arm=tag,work=logs,examples=examples,time_s=NOW()-begin,
             hit=sum(sum(v['correct']) for v in examples.values()),complete=sum(all(v['correct']) for v in examples.values()),
             nll=math.fsum(x for v in examples.values() for x in v['nll'])/sum(len(v['nll']) for v in examples.values()))
    need(len(examples)==256,'fit')
    ps.record(OUT/(tag+'-training.json'),rec)
    event('train-result',arm=tag,targets=rec['complete'],hits=rec['hit'],nll=rec['nll'],seconds=rec['time_s'])


def generate(serve,arm,requests,plan,hooks):
    prefix='examples' if arm=='examples' else 'base'
    begin=NOW()
    batches=[]
    generated={}
    for j,block in enumerate(plan['requests'][prefix]):
        batch={k:requests[prefix][k] for k in block['keys']}
        raw,details=serve.generate(batch,hooks,LIMIT)
        need(set(raw)==set(batch) and not set(raw)&set(generated),'generation partition')
        need(all(details[k]==block[k] for k in ['nodes','keys','prefix']) and details['inputs']==block['stored'],'framing')
        batches.append(details)
        generated.update(raw)
        event('calls',arm=arm,batch=j,seconds=details['seconds'],tokens=details['emitted'],sha=details['output_ids'])
    need(len(generated)==128,'all prompts')
    blob=rep(generated).encode()
    with (OUT/(arm+'.private')).open('xb') as f:f.write(blob)
    report=dict(name=arm,sha=digest(blob),rows=len(generated),tokens=sum(map(len,generated.values())),
                seconds=NOW()-begin,batches=batches)
    ps.record(OUT/(arm+'.json'),report)
    event('generated',arm=arm,sha=report['sha'],seconds=report['seconds'])


def readouts(m,rt,serve,tag,keep,hooks,ref):
    tic=NOW()
    z=serve.full([r[2] for r in keep],hooks)
    a=ps.summary(z,None)
    d=(z-ref).double()
    a.update(changed=sum(a0!=a1 for a0,a1 in zip(a['top'],ref.argmax(1).tolist(),strict=True)),
             rms=float(d.square().mean().sqrt()),maximum=float(d.abs().max()),s=NOW()-tic)
    ps.record(OUT/(tag+'-retention.json'),a)
    ls.stable(m,rt)
    return a


def run():
    from run import root,model,initialize,tokenizer
    need(sys.argv[1:]==['--ranks'] and t.get_num_threads()==6,'invocation')
    need(TK==digest((root/'tokenizer.json').read_bytes()) and gs.PIN.hex()==digest((root/'manifest.json').read_bytes()),'source')
    data,plan=permitted(tokenizer)
    rows=data['fit']
    keep=measure.keep(tokenizer)
    t.set_grad_enabled(False)
    begin=NOW()
    m=initialize()
    rt=ls.setup(m,model,os.environ['LIFT'])
    serve=PolicyStream(m,model,rt)
    first=ls.stamp(m)
    ref=serve.full([q[2] for q in keep])
    baseline=ps.summary(ref,None)
    need(first==read(HERE/'veto.json')['whole'] and rt.root==SITE,'model')
    need(baseline['sha']==read('policies-run/opening.json')['facts']['raw_sha'],'probes')
    ps.record(OUT/'opening.json',dict(whole=first,root=SITE,probes=baseline,parity=serve.parity(keep),
                                     elapsed=NOW()-begin,inputs=pin(data)))
    serve.release()
    event('opened',seconds=NOW()-begin,root=SITE)
    start,diagnostic=initial(m,rt,rows,plan,model)
    for rank in RANKS:
        train(m,rt,rows,rank,start,plan,model)
        need(gs.anchors(rt.matrices)==SITE,'mutated weights')
        gc.collect()
    del start
    event('all-frozen',seconds=NOW()-begin)
    tic=NOW()
    requests,_=prompts(tokenizer,data)
    retrieve=NOW()-tic
    for tag in ('base',*['r'+str(k) for k in RANKS],'examples'):
        tick=NOW()
        active=tag.startswith('r')
        hooks=[rf.unpack((OUT/(tag+'.bin')).read_bytes())] if active else []
        elapsed=NOW()-tick
        if active:diagnose(m,rows,plan,model,tag,hooks)
        readouts(m,rt,serve,tag,keep,hooks,ref)
        generate(serve,tag,requests,plan,hooks)
        serve.release()
        del hooks
        gc.collect()
        ls.stable(m,rt)
        need(gs.anchors(rt.matrices)==SITE,'projection')
        replay=serve.full([q[2] for q in keep])
        need(t.equal(ref.view(t.int32),replay.view(t.int32)),'unchanged logits')
        record=dict(root=SITE,load=elapsed,restore=ps.summary(replay,None),seconds=NOW()-tick,
                    retrieval_s=retrieve if tag=='examples' else 0.)
        ps.record(OUT/(tag+'-clear.json'),record)
        event('cleared',arm=tag,root=SITE,s=record['seconds'])
    last=ls.stamp(m)
    need(last==first and not rt.active and rt.sha==SITE,'final')
    ps.record(OUT/'closing.json',dict(full=last,elapsed=NOW()-begin,probe=baseline['sha'],root=SITE,peak=ps.peak()))
    event('complete',s=NOW()-begin,whole=last,root=SITE)


if __name__=='__main__':run()
