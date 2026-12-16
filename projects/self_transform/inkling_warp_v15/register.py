"""Transfer a fixed bit from the first visit to the end of the unmodified third."""
from contextlib import contextmanager
import resource
from time import perf_counter
import torch as t
import torch.nn.functional as F

from mask import check,emit,sha,attach,runtime,Resident
from common import raw
from live import groups
from mediation import TRACE
from concepts import examples,cue_sets


def make(tok,head,phrases):
    signed={}
    for phrase,v in zip(phrases,(1,-1),strict=True):
        for j in tok.encode(' '+phrase,add_special_tokens=False).ids:
            signed[j]=signed.get(j,0)+v
    terms=sorted((j,k) for j,k in signed.items() if k)
    check(0<len(terms)<=32 and max(abs(k) for j,k in terms)<128,'terms')
    direction=sum(k*head[j].float() for j,k in terms)
    check(direction.norm()>0,'direction')
    return F.normalize(direction,dim=0),len(terms)


@contextmanager
def panel(s,delta,weight):
    orig=s.serve.normal
    tag=dict(call=0)
    def block(m,i,h,states,msg):
        j=tag['call']
        check(TRACE[j]==i and ((msg is None)==(not 18<=j<42)),'trace')
        tag['call']=j+1
        z=orig.block(m,i,h,states,msg)
        if j==10:
            pos=tag['pos']
            before=z[pos]
            tag['input']=F.normalize(before,dim=1)
            if weight:
                z=z.clone()
                z[pos]=before+weight*before.norm(dim=1,keepdim=True)*delta
        if j in (10,41,47):
            tag[j]=F.normalize(z[tag['pos']],dim=1)
        return z
    try:
        s.serve.normal=type('ProbeChannel',(orig,),dict(block=block))
        yield tag
    finally:
        s.serve.normal=orig


def run(s,items,direction,level):
    from run import Paths
    a={k:[] for k in ('input',10,41,47)}
    logits=[]
    order=[]
    with panel(s,direction,level) as rec:
        for q in groups(items,cap=16):
            seq=list(q.values())
            rec['pos']=Paths(seq).ends
            rec['call']=0
            z=s.serve.full(seq,[])
            check(rec['call']==48 and t.isfinite(z).all(),'schedule')
            logits.append(sha(raw(z.contiguous())))
            order.extend(q)
            for k in a:
                a[k].append(rec[k])
    check(len(set(order))==len(order)==256,'cases')
    idx=[order.index(k) for k in range(256)]
    return {k:t.cat(v)[idx] for k,v in a.items()},sha(''.join(logits).encode())


def main():
    runtime('st15_register','concepts.py,retain')
    tok=attach()
    start=perf_counter()
    session=Resident(tok)
    head=session.model.d['lm_head.weight']
    queries=[dict(case=i,ids=tok.encode(z[-1],add_special_tokens=False).ids)
             for i,z in enumerate(examples())]
    read,_=make(tok,head,('Yes','No'))
    seed=t.Generator().manual_seed(151923)
    control=F.normalize(t.randn(2304,generator=seed),dim=0)
    base,h=run(session,queries,read,0.)
    emit(event='reference',logits=h,points=len(queries))
    for table in ('lm_head.weight','model.embed_tokens.weight'):
        for j,pair in enumerate(cue_sets()):
            signals=[]
            for terms in pair:
                a,n=make(tok,session.model.d[table],terms)
                signals.append(dict(words=n,values=(base['input'][64*(j//3):64*(j//3+1)]@a).tolist()))
            emit(event='read',table=table,policy=j//3,draw=j%3,signals=signals)
    repeated,h2=run(session,queries,read,0.)
    check(h==h2 and all(t.equal(v,repeated[k]) for k,v in base.items()),'repeat')
    emit(event='repeat',logits=h2)
    for arm,vector in [('lexical',read),('random',control)]:
        u,a=run(session,queries,vector,.02)
        v,b=run(session,queries,vector,-.02)
        check(t.equal(u['input'],v['input']) and t.equal(u['input'],base['input']),'causality')
        for k in (10,41,47):
            for label,d in [('same',vector),('lexical',read)] if arm=='random' else [('same',vector)]:
                emit(event='contrast',arm=arm,reader=label,slot=k,
                     signal=(((u[k]-v[k])@d)*.5).tolist(),background=(base[k]@d).tolist(),
                     positive=a,negative=b)
        session.verify(arm,full=True)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20 and
              perf_counter()-start<40*60,'budget')
    emit(event='complete',seconds=perf_counter()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main()
