"""Descriptive analysis of frozen fitting gradients. No optimizer and no generation."""
from __future__ import annotations
import hashlib,os,sys,time,math
from pathlib import Path
import torch as t
import torch.nn.functional as F
import backprop as bp
import target_loss as cost
import learn_seq as ls
import rank_factors as rf
from roles import split,read,need,ROLES,SYN,digest

BASE=Path('slot-ranks')
DIR=Path('call_gradients')
TAGS=('base','r4','r32')
TOTAL=3611


def dot(x,y):
    return float((x.double()*y.double()).sum())


@t.no_grad()
def component(g,s):
    c=g-s
    all_stats={}
    for name,a in (('whole',g),('syntax',s),('content',c)):
        u,d,v=t.linalg.svd(a,full_matrices=False)
        norm_sq=dot(a,a)
        need(t.isfinite(d).all().item() and norm_sq>0,'valid spectrum')
        cumulative=d.double().square().cumsum(0)/norm_sq
        need(abs(float(cumulative[-1])-1)<1.e-4,'spectrum energy')
        all_stats[name]=dict(norm_sq=norm_sq,**rf.metrics(d.double()),
                    singular=d[:32].tolist(),sha=hashlib.sha256(memoryview(a.contiguous().numpy()).cast('B')).hexdigest())
        if name=='whole':
            left=u[:,:4].double()
            right=v[:4,:].double()
            top=d[:4].double()
            p=(left*top[None,:])@right
            denominator=dot(p,p)
            numerator=dot(s,p)
            other=dot(c,p)
        del u,d,v
    need(abs((numerator+other)/denominator-1)<1.e-4,'projection identity')
    cross=dot(s,c)
    product=math.sqrt(dot(s,s)*dot(c,c))
    return dict(energy=all_stats,denominator=denominator,syntax=numerator,content=other,
                share=numerator/denominator,inner=cross,cosine=cross/product)


def pass_one(m,tree,y,roles,overlay,first):
    """Exactly the original adjoint, partitioned only after the full head."""
    att=m.attention
    if first:att.taps=[]
    par=[att.layers[i] for i in rf.SITES]
    for p in par:
        need(p.grad is None and not p.requires_grad,'dirty state')
        p.requires_grad_(True)
    checks={}
    try:
        with t.enable_grad():
            h=bp.features(m,tree,overlay)
        loss,hits,adj=cost.pass_vjp(h,m.d['lm_head.weight'],y)
        z=m.logits(h.detach())
        scores=F.cross_entropy(z,y,reduction='none')
        correct=z.argmax(1)==y
        need(abs(float(loss)-float(scores.mean()))<1.e-4 and hits==int(correct.sum()),'head agreement')
        del z
        mask=t.tensor([k in SYN for k in roles],dtype=t.bool)[:,None]
        def grad(q,retain):
            a=t.autograd.grad(h,par,grad_outputs=q,retain_graph=retain)
            return dict(zip(rf.SITES,a,strict=True))
        whole=grad(adj,True)
        if first:
            checks['visits']=bp.compare_taps(whole,att.taps)
        syntax=grad(adj*mask,first)
        if first:
            content=grad(adj*(~mask),False)
            checks['closure']={k:float((whole[k]-syntax[k]-content[k]).norm()/whole[k].norm()) for k in rf.SITES}
            need(max(checks['closure'].values())<.0001,'masked VJP')
        return whole,syntax,float(loss),scores.tolist(),correct.tolist(),checks
    finally:
        att.taps=None
        for p in par:
            p.requires_grad_(False)
            need(p.grad is None,'unintended write')


def same_spectrum(measured,frozen):
    # The fresh PyTorch summary has integer ranks. JSON object keys are strings.
    return (set(measured)==set(rf.RANKS) and set(frozen)==set(map(str,rf.RANKS))
            and all(abs(measured[k]-frozen[str(k)])<1.e-4 for k in rf.RANKS))


def analyze(m,rt,model,label,train,layout,role_table,source):
    start=time.perf_counter()
    traces=[]
    examples={}
    sums=[{},{}]
    overlay=[]
    if label!='base':
        file=(BASE/(label+'.bin')).read_bytes()
        need(hashlib.sha256(file).hexdigest()==read(BASE/(label+'-fit.json'))['packet']['sha'],'factor identity')
        overlay=[rf.unpack(file)]
    for k,(batch,plan) in enumerate(zip(cost.order(train,0,8),layout,strict=True)):
        model.guard(32)
        tick=time.perf_counter()
        tree,y,n=cost.trace(batch)
        need(plan['keys']==[r['case'] for r in batch] and n==plan['n'] and len(tree.ids)==plan['nodes'],'batch')
        tags=[v for q in batch for v in role_table[q['case']]]
        need(len(tags)==n,'tokens')
        g,s,cost_value,losses,hits,proof=pass_one(m,tree,y,tags,overlay,k==0)
        if k==0:check=proof
        for total,take in zip(sums,(g,s),strict=True):
            for i,p in take.items():
                if i not in total:total[i]=p.mul_(n/TOTAL)
                else:total[i].add_(p,alpha=n/TOTAL)
        del g,s,p,take
        offset=0
        for row in batch:
            last=offset+len(row['goal'])
            name=row['case']
            examples[name]=dict(roles=tags[offset:last],losses=losses[offset:last],hits=hits[offset:last])
            offset=last
        need(offset==n,'total')
        ls.stable(m,rt)
        rec=dict(step=k,positions=n,loss=cost_value,hits=sum(hits),seconds=time.perf_counter()-tick)
        traces.append(rec)
        ls.event('attribution',arm=label,**rec)
    need(len(examples)==256 and len(traces)==32 and sum(u['positions'] for u in traces)==TOTAL,'exposures')
    parts={i:component(sums[0].pop(i),sums[1].pop(i)) for i in rf.SITES}
    initial=read(BASE/'initial.json')
    if label=='base':
        for site in rf.SITES:
            original=initial['energy'][str(site)]
            a=parts[site]['energy']['whole']
            need(same_spectrum(a['captured'],original['captured']),'initial spectrum')
        need(sum(x['hits'] for x in traces)==sum(x['hits'] for x in initial['batches']),'original tokens')
    else:
        reference=read(BASE/(label+'-training.json'))['examples']
        for name,r in examples.items():
            need(r['hits']==reference[name]['correct'] and all(abs(v-w)<1.e-4
                 for v,w in zip(r['losses'],reference[name]['nll'],strict=True)),'factor replay')
    ls.ps.record(DIR/(label+'.json'),dict(label=label,roles=source,proof=check,spectra=parts,
                   rows=traces,examples=examples,seconds=time.perf_counter()-start))
    ls.event('analyzed',arm=label,seconds=time.perf_counter()-start)


def main():
    from run import initialize,model,tokenizer
    t.set_grad_enabled(False)
    need(sys.argv[1:]==['--frozen'] and t.get_num_threads()==6 and (BASE/'closing.json').exists(),'frozen outputs')
    train,table,meta=split('slot_calls/slot-inputs.json',tokenizer)
    need(meta==read(DIR/'splits.json') and meta['fit']==read(BASE/'initial.json')['fit'],'membership')
    schedule=read('slot_calls/schedule.json')['fit']['0']
    m=initialize()
    rt=ls.setup(m,model,os.environ['LIFT'])
    initial=ls.stamp(m)
    need(initial==read(BASE/'opening.json')['whole'],'base checkpoint')
    for k in TAGS:
        analyze(m,rt,model,k,train,schedule,table,meta)
        ls.stable(m,rt)
        need(ls.gqa.anchors(rt.matrices)==rt.root,'site parity')
    need(ls.stamp(m)==initial,'full checkpoint')
    ls.event('closed',whole=initial)

if __name__=='__main__':main()
