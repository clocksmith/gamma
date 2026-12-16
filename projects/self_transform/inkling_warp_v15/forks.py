"""Record the rank of the required token at each validation branch, before any edits to the cache."""
import json
from pathlib import Path
import sys
from time import perf_counter as clock
import torch as t

from mask import check,emit,runtime,Resident,attach,sha
from common import raw
from tape import precompute
from calls import orders
from call_language import END,BAR,EQ,Language
from call_head import bucket,step,unpack,MODES,objective
from desk_serve import INPUTS,load
from desks import key
from smallfit import ceiling

PIN='60d5411b36b0660b22a10461d97d7392f9a0c91846fa38107fdc32a088755314'


def stages(lang,d,request):
    g=lang.start(d,request['ids'])
    rows=[]
    for y in request['goal']:
        options=g.allowed()
        if len(options)>1:
            phase='A' if g.phase==0 else 'N' if g.phase==1 else 'F' if not g.part else 'B'
            what=phase if g.phase!=2 else 'end' if y==END else 'bar' if y==BAR else 'copy'
            rows.append((phase,what,len(options),options.index(y)))
        g.feed(y)
    check(g.phase==-1 and rows,'valid')
    return rows


def candidates(states,params,head):
    h,g,ids,y,_=states
    z=step(h,params,g)
    vocab=head[ids.clamp_min(0)].float()
    scores=30*t.tanh((vocab*z[:,None]).sum(-1)/30)
    scores=scores.masked_fill(ids<0,-t.inf)
    # Stable tie-breaking by token ID, as in the vocabulary's ordinary argmax.
    check(t.isfinite(scores[ids>=0]).all(),'finite choices')
    correct=scores.gather(1,y[:,None])
    lower=ids<ids.gather(1,y[:,None])
    ranks=1+((scores>correct)|((scores==correct)&lower)).sum(-1)
    check(t.equal(ranks==1,scores.argmax(1)==y),'rank')
    return ranks.tolist()


def main(source,store,listing):
    start=clock()
    runtime('st15_forks','desks.json:validation-catalog-64+retain,choice01')
    check(sha(listing.read_bytes())==PIN,'selection')
    book=json.loads(listing.read_bytes())
    tasks=load(source)
    batches=orders(tasks)[1]
    dmap={q['case']:d for d,data in tasks.items() for q in data['val']['catalog']}
    resident=Resident(attach())
    lang=Language(resident.tok,tasks)
    head=resident.model.d['lm_head.weight']
    programs={'base':None}
    for m in MODES:
        b=(store/(m+'.bin')).read_bytes()
        check(sha(b)==book[m],'packet')
        programs[m]=unpack(lang.schema,m,b)
    emit(event='validation',arms=list(programs),selection=PIN,schema=sha(lang.schema),input=INPUTS)
    for j,group in enumerate(batches):
        d,={dmap[q['case']]for q in group}
        stamp=clock()
        history,target=precompute(resident,group)
        h=history[:,0].contiguous()
        state=bucket(lang,d,group,h,target)
        positions=sum([stages(lang,d,q)for q in group],[])
        check(state[3].tolist()==[x[-1] for x in positions],'index')
        check((state[2]>=0).sum(1).tolist()==[x[-2] for x in positions],'choices')
        if not j:
            for p in programs.values():objective(state,p,head,1,resident.model.logits)
        ranks=list(zip(*(candidates(state,p,head) for p in programs.values()),strict=True))
        cases=[]
        for q in group:
            chosen=[]
            for a,b,n,_ in stages(lang,d,q):
                chosen.append([a,b,n,*ranks.pop(0)])
            cases.append(dict(case=key(q['case']),branches=chosen))
        check(not ranks,'coverage')
        emit(event='ranked',desk=d,index=j,positions=len(h),features=sha(raw(h)),target=sha(raw(target)),
             cases=cases,seconds=clock()-stamp,peak_kib=ceiling())
    resident.verify('validation',full=True)
    check(clock()-start<25*60,'time')
    emit(event='complete',seconds=clock()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
