"""Can a disjoint expert intervention work when first applied at the final prompt row?"""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as tick
import sys
import torch as t
from mask import HERE,Resident,check,emit,rows,attach,runtime,sha
from live import groups,write,PROBES
from onset import one
from mediation import TRACE
from factors import decode
from programs import experts
from width import blend,memory

PACKETS=('blend01_calibrated','orders01_logit2','orders01_logit3')


@contextmanager
def turn(run,packet,zero=False):
    values,alpha,beta=decode(packet)
    check(alpha==beta==1.5,'frozen gains')
    table=t.tensor(values,dtype=t.float32)*(0 if zero else alpha)
    s=run.serve
    normal,fast=s.normal,s.faster
    meter=dict(steps=0,prompt=0,read=0,decode=0,rows=0)
    targets=None
    def moe(m,x,w,i):
        nonlocal targets
        slot=meter['steps']%48
        check(m is run.model and TRACE[slot]==i,'order')
        if slot==0:
            cache=getattr(m,'history',None)
            if cache is not None and cache.tree is None:
                targets=None
                meter['decode']+=len(x)
            else:
                ends=cache.tree.ends if cache is not None else m.conv.__self__.ends
                targets=t.tensor(sorted(set(ends)),dtype=t.long)
                check(0<len(targets)<len(x) and targets.min()>=0 and targets.max()<len(x),'ends')
                meter['prompt']+=len(targets)
                meter['read']+=len(x)
        meter['steps']+=1
        z=x@w['mlp.gate.weight'].T
        if 18<=slot<42:
            d=table[slot-18]
            if targets is None:
                z=z+d
                meter['rows']+=len(z)
            else:
                z.index_copy_(0,targets,z.index_select(0,targets)+d)
                meter['rows']+=len(targets)
        p=z.sigmoid()
        ids=(p+w['mlp.gate.e_score_correction_bias']).argsort(dim=1,descending=True,stable=True)[:,:8].contiguous()
        return blend(p.gather(1,ids),experts(s.api,x,w,i,ids,None),8)
    try:
        s.normal=type('FinalRow',(normal,),dict(moe=moe))
        s.faster=type('LaterRow',(fast,),dict(moe=moe))
        yield meter
        check(meter['steps']%48==0 and meter['rows']==24*(meter['prompt']+meter['decode']),'positions')
    finally:
        s.normal,s.faster=normal,fast


def main(out,labels):
    runtime('st15_turn','dev-prompts,retain')
    begin=tick()
    check(labels in ('1','23'),'phase')
    packets=[(HERE/'receipts'/(q+'.bin')).read_bytes() for q in PACKETS]
    tok=attach()
    items=rows(tok,'dev')
    empty={q['case']:[] for q in items}
    emit(event='plan',group=labels,packets=list(map(sha,packets)))
    run=Resident(tok)
    with turn(run,packets[0],True):
        check(run.facts()['sha']==PROBES,'zero')
    for k in labels:
        arm='turn'+k
        packet=packets[int(k)-1]
        with turn(run,packet) as count:
            facts=run.facts()
            check(count['prompt']==16 and count['decode']==0,'probes')
            emit(event='active',arm=arm,**facts)
            results={}
            for j,batch in enumerate(groups(items)):
                replies,detail=one(run,batch,empty)
                emit(event='batch',arm=arm,index=j,**detail)
                results.update(replies)
            check(set(results)==set(empty) and count['prompt']==32 and
                  count['decode']==sum(v['tokens']-1 for v in results.values()),'coverage')
            path=out/(arm+'.predictions')
            write(path,results)
            emit(event='decode',arm=arm,sha=sha(path.read_bytes()),**count)
        run.verify(arm,full=True)
        check(tick()-begin<600*len(labels),'limit')
    emit(event='complete',seconds=tick()-begin,peak=memory())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
