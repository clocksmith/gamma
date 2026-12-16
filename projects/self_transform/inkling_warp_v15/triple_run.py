"""Run multistep factual checks while the expert set is actually restricted."""
from contextlib import contextmanager, nullcontext
import json
from pathlib import Path
import sys
from time import perf_counter as now
import torch as t

from mask import HERE,Resident,check,emit,runtime,sha,attach,source
from live import groups
from mediation import TRACE
from programs import bind,unpack,experts
from visits import activate
from resident_plan import unpack as read_support
from width import blend,memory
from width_plan import BASE

INPUT='b4905dbc46ee988fd9819a39617c295249d08a1c192abeff58a5c07e8af787c4'
ARMS=('ordinary','fresh','timed')
SETTINGS=('full','half','six')


@contextmanager
def execution(run,policy,bank):
    service=run.serve
    normal,fast=service.normal,service.faster
    count=dict(steps=0,rows=0,tail=0,rejected=0,narrow=0)
    allowed=[t.tensor(row,dtype=t.long) for row in bank]
    def moe(m,x,w,i):
        check(i==TRACE[count['steps']%48] and m is run.model,'visit')
        count['steps']+=1
        n=len(x)
        count['rows']+=n
        late=hasattr(m,'history') and m.history.tree is None
        if late:count['tail']+=n
        s=t.sigmoid(x@w['mlp.gate.weight'].T)
        score=s+w['mlp.gate.e_score_correction_bias']
        ids=score.argsort(dim=1,descending=True,stable=True)[:,:8].contiguous()
        if policy=='half' and late:
            rank=score[:,allowed[i]].argsort(dim=1,descending=True,stable=True)[:,:8]
            chosen=allowed[i][rank].contiguous()
            count['rejected']+=int((~(ids[:,:,None]==chosen[:,None,:]).any(2)).sum())
            ids=chosen
        k=6 if late and policy=='six' and (i<6 or i>=18) else 8
        if k==6:count['narrow']+=n
        return blend(s.gather(1,ids),experts(service.api,x,w,i,ids,None),k)
    try:
        service.normal=type('TripleFull',(normal,),dict(moe=moe))
        service.faster=type('TripleTail',(fast,),dict(moe=moe))
        yield count
        check(count['steps']%48==0 and count['tail']>0 and
              count['narrow']==(count['tail']//4 if policy=='six' else 0),'intervention')
    finally:
        service.normal,service.faster=normal,fast


def main(profile,expected):
    start=now()
    runtime('st15_triples','public-triples,retain')
    tok=attach()
    from corpus import PREFACE,USER,MODEL,END,STOP
    raw=(HERE/'triples.inputs').read_bytes()
    check(sha(raw)==INPUT,'questions')
    items=[dict(case=k,ids=tok.encode(PREFACE+USER+q+END+MODEL,add_special_tokens=False).ids)
           for k,q in json.loads(raw).items()]
    check(len(items)==48 and max(len(t['ids']) for t in items)<480,'inputs')
    support=profile.read_bytes()
    bank=read_support(support)
    check(sha(support)==expected and all(len(r)==64 for r in bank),'profile')
    timed=source()
    fresh=(HERE/'receipts/breadth01_attention1.bin').read_bytes()
    check(sha(fresh)==BASE,'source')
    emit(event='plan',timed=sha(timed),fresh=sha(fresh),profile=expected,questions=sha(raw),stop=STOP)
    run=Resident(tok)
    for j,name in enumerate(ARMS):
        context={'ordinary':nullcontext,'timed':lambda:activate(run,'e101',timed),
                 'fresh':lambda:bind(run,'attention',unpack(fresh,'attention',3))}[name]
        reference=None
        for policy in SETTINGS:
            arm=name+'_'+policy
            startarm=now()
            heads=[]
            with context(),execution(run,policy,bank) as count:
                emit(event='active',arm=arm,**run.facts())
                for i,rows in enumerate(groups(items)):
                    z,stats=run.serve.generate(rows,limit=16)
                    heads.append(stats['first_logits'])
                    check(set(rows)==set(z),'cases')
                    output={}
                    for key,tokens in z.items():
                        end=tokens[-1]==STOP
                        check((end or len(tokens)==16) and STOP not in tokens[:-1],'end')
                        text=tok.decode(tokens[:-1] if end else tokens,skip_special_tokens=False)
                        output[key]=dict(text=text,ids=tokens)
                    common={k:stats[k] for k in ('first_logits','output_ids','nodes','prefix','emitted','inputs','cache_bytes')}
                    emit(event='batch',arm=arm,index=i,output=output,**common)
            if reference is None:reference=heads
            check(reference==heads,'prompt changes')
            run.verify(arm,full=True)
            emit(event='closed',arm=arm,seconds=now()-startarm,peak=memory(),**count)
            check(now()-start<3300,'time')
    emit(event='complete',seconds=now()-start,peak=memory())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
