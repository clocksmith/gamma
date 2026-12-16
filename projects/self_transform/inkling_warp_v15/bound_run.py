"""Cross the existing edit with retrieval. Measure when the edit should begin."""
from contextlib import contextmanager
from time import perf_counter as clock
from pathlib import Path
import sys
import torch as t
from bound_book import expand,requests,EDIT,HEADER
from call_head import decoder
from mask import sha,check,runtime,emit,Resident,attach
from desk_serve import load,predict,INPUTS
from desks import DESKS
from smallfit import ceiling
from programs import correction,NAMES
from pointer_bind import scatter
from mediation import TRACE

PIN='e329e51ade8370829172802e4b2ae70dc7a3795eaf34f44b665a25737a2acfd0'
ORDER=('earlier','turn')
SITES=[(i,k) for i in TRACE for k in NAMES[:3]]


@contextmanager
def policy(run,mode,edit):
    a=run.model.attention
    s=run.serve
    check('prefill' in vars(s) and 'read' not in vars(a) and 'verify' not in vars(a),'bindings')
    read,finish,pre=a.read,a.verify,s.prefill
    active=None
    j=0
    earlier=None
    cost=dict(earlier=0,current=0,forwards=0)
    def prefill(seqs,lim):
        nonlocal active
        active=[dict(ids=u) for u in seqs]
        try:return pre(seqs,lim)
        finally:active=None
    def apply(x,i,k):
        nonlocal j,earlier
        z=read(x,i,k)
        if k not in NAMES[:3]:return z
        check(SITES[j]==(i,k),'site')
        if j==0 and active is not None:
            path=run.model.history.tree
            earlier=scatter(path,active,path.ends)<0
            check(0<int(earlier.sum())<len(earlier)==len(x),'prefix')
            cost['earlier']+=int(earlier.sum())
            cost['current']+=len(x)-int(earlier.sum())
        j+=1
        y=correction(x,z,edit[i,NAMES.index(k)])
        # Keep the exact full-row arithmetic in both arms, even on inactive rows.
        if earlier is not None and mode=='turn':return t.where(earlier[:,None],z,y)
        return y
    def verify():
        nonlocal j,earlier
        result=finish()
        check(j==len(SITES),'loop order')
        j,earlier=0,None
        cost['forwards']+=1
        return result
    try:
        s.prefill=prefill
        a.read,a.verify=apply,verify
        yield cost
    finally:
        s.prefill=pre
        del a.read,a.verify
        check(not hasattr(run.model,'history'),'cached rows')


def main(source,archive,out):
    start=clock()
    runtime('st15_bound','input-only requests + 192 demonstrations + rank-one')
    tasks=load(source)
    original=archive.read_bytes()
    check(sha(original)==PIN,'identity')
    resident=Resident(attach())
    _,seed,book,delta=HEADER.unpack_from(original)
    emit(event='bundle',size=len(original),archive=sha(original),seed=seed,book=book,delta=delta,edit=EDIT,input=INPUTS)
    for j,d in enumerate(DESKS):
        for i in range(2):
            m=ORDER[(j+i)%2]
            arm=d+'_'+m
            before=clock()
            lang,tables,q=expand(resident.tok,original)
            compiled=clock()
            rows=requests(lang,tables,d,tasks[d]['dev']['catalog'])
            check(rows==tasks[d]['dev']['near'],'different inputs')
            n=sum({w.data_ptr():w.nbytes for group in q.values() for w in group}.values())
            with decoder(resident,lang,d,None),policy(resident,m,q) as cost:
                emit(event='attached',arm=arm,bytes=n,schema=sha(lang.schema),expand=compiled-before,
                     retrieve=clock()-compiled)
                emit(event='active',arm=arm,**resident.facts())
                predict(resident,rows,arm,out)
                stop=clock()
            del lang,tables,q,rows
            released=clock()
            resident.verify(arm,full=i==1)
            emit(event='closed',arm=arm,undo_s=released-stop,verify_s=clock()-released,**cost)
            check(clock()-start<160*60,'time')
    emit(event='complete',seconds=clock()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(*[Path(x).resolve() for x in sys.argv[1:]])
