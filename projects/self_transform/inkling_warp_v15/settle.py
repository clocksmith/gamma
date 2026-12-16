"""Compare changes in the current answer position after one, two or three quarters of Coda experts are omitted."""
from contextlib import contextmanager
import json
from time import perf_counter
import torch as t

from mask import HERE,check,sha,raw,emit,attach,runtime,Resident
from programs import bind,experts,unpack
from width import memory,blend
from width_plan import BASE
from twigs import branch,TRACE

TRACE_HASH='644fd837161920cbaa8e85274bb90080609747fcd6b39795a25111d51116dbee'
PROMPTS='f673522ca938ce1e6283c6f20d96d7f56fe0009f25e97adf10e8104178ba5666'
ANSWERS='39e923a036a280dc28cc28171e49223ec0a5a3ecd01482b0e5891956d23dcafc'


def plans(src):
    def get(f,h):
        b=(src/f).read_bytes()
        check(sha(b)==h,'source')
        return b
    def dig(x):
        return sha(json.dumps(x,separators=(',',':')).encode())
    events=list(map(json.loads,get('events.jsonl',TRACE_HASH).splitlines()))
    data=json.loads(get('inputs.json',PROMPTS))['cases']
    answers=json.loads(get('fresh.generated',ANSWERS))
    rows=[r for r in events if r.get('arm')=='fresh' and r.get('kind')=='code']
    check(len(rows)==len(data)==len(answers)==16,'size')
    return [(x['ids'],y['ids'],r['choices']) for x,y,r in zip(data,answers,rows,strict=True)
            if x['case']==y['case']==r['case'] and dig(x['ids'])==r['prompt'] and dig(y['ids'])==r['choices']]


@contextmanager
def observe(run,program,take,leaves,n):
    s=run.serve
    old=s.normal
    seen=[]
    def moe(m,x,w,i):
        slot=len(seen)
        check(i==TRACE[slot] and m is run.model,'slots')
        prob=t.sigmoid(x@w['mlp.gate.weight'].T)
        rank=prob+w['mlp.gate.e_score_correction_bias']
        idx=rank.argsort(dim=1,descending=True,stable=True)[:,:9].contiguous()
        ids=idx[:,:8].contiguous()
        p=prob.gather(1,ids)
        if slot<42:
            k=ids[take].view(-1,n,8)
            check(t.equal(k,k[:1].expand_as(k)),'noncausal effect')
            margins=rank[take[:n]].gather(1,idx[take[:n]])
            seen.append((k[0].clone(),margins[:,7]-margins[:,8],x[take[:n]].clone() if slot in (29,41) else None))
        else:
            seen.append(None)
        y=experts(s.api,x,w,i,ids,None)
        v=blend(p,y,8)
        if slot>=42:
            for j,width in enumerate((2,4,6)):
                ix=leaves[j]
                v[ix]=blend(p[ix],y[ix],width)
        return v
    with bind(run,'attention',program):
        try:
            s.normal=type('CodaShape',(old,),dict(moe=moe))
            yield seen
            check(len(seen)==48,'visits')
        finally:
            s.normal=old


def signals(seen):
    a=t.stack([x[0] for x in seen[6:42]]).view(3,12,-1,8)
    def count(x,y):
        return (x.unsqueeze(-1)==y.unsqueeze(-2)).any(-1).sum((0,2))
    sharing=count(a[1],a[2])
    before=count(a[0],a[1])
    confidence=t.stack([x[1] for x in seen[30:42]]).mean(0)
    similarity=t.nn.functional.cosine_similarity(seen[29][2],seen[41][2])
    return dict(overlap=sharing.tolist(),gain=(sharing-before).tolist(),
        earlier=before.tolist(),gap=confidence.tolist(),cosine=similarity.tolist())


def trial(run,program,plan):
    from run_policy import trie
    start=perf_counter()
    prompt,answer,ref=plan
    full=prompt+answer[:-1]
    graph=trie([full])
    ends=list(range(len(prompt),len(full)))  # Only inputs generated after prefill.
    n=len(ends)
    leaves=branch(graph,ends,4)
    take=ends+leaves.flatten().tolist()
    check(n>0 and max(take)<len(graph.ids),'indices')
    s=run.serve
    with observe(run,program,take,leaves,n) as seen:
        s.set([],False)
        try:
            s.m.dist=graph.dist
            s.m.conv=graph.conv
            z=s.forward(graph.ids,[len(prompt)-1]+take)
        finally:
            s.clear()
    z0=z[0]
    x=z[1:].reshape(5,n,-1)
    delta=float((x[4]-x[0]).abs().max())
    check(t.isfinite(z).all() and delta<=.05 and t.equal(x[4].argmax(1),x[0].argmax(1)),'neutral')
    base=x[0].argmax(1)
    choices=x[1:4].argmax(2)
    ok=choices==base[None]
    regret=(x[1:4].amax(2)-x[1:4,t.arange(n),base]).clamp_min(0)
    prev=t.cat((z0[None],x[0,:-1])).topk(2,dim=1).values
    cpu=t.cat((z0.argmax().reshape(1),base))
    return dict(answers=ref,positions=n,nodes=len(graph.ids),neutral=delta,
        device_changes=int((cpu!=t.tensor(answer)).sum()),logits=sha(raw(z)),
        previous=(prev[:,0]-prev[:,1]).tolist(),ok=ok.int().tolist(),regret=regret.tolist(),
        **signals(seen),seconds=perf_counter()-start,peak_kib=memory())


def main():
    runtime('st15_settle','device01-open-prompts,device01-gpu-generated,retain')
    start=perf_counter()
    plans0=plans(HERE.parent/'device01')
    packet=(HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(len(plans0)==16 and sha(packet)==BASE,'inputs')
    program=unpack(packet,'attention',3)
    run=Resident(attach())
    with bind(run,'attention',program):
        facts=run.facts()
    check(facts['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44','specialist')
    emit(event='control',source=BASE,**facts)
    risk={}
    for i,plan in enumerate(plans0+[plans0[0]]):
        check(perf_counter()-start<24*60,'wall')
        row=trial(run,program,plan)
        if i==0:reference=row['logits']
        if i<8:
            for k,match in zip(plan[1][:-1],row['ok'][0],strict=True):
                hits,total=risk.get(k,(1,2))
                risk[k]=hits+match,total+1
        elif i<16:
            row['language']=[a/b for a,b in (risk.get(k,(1,2)) for k in plan[1][:-1])]
        if i==16:check(row['logits']==reference,'repeat')
        emit(event='trial' if i<16 else 'repeat',index=i,**row)
    run.verify('settle',full=True)
    emit(event='complete',seconds=perf_counter()-start,peak_kib=memory())


if __name__=='__main__':
    main()
