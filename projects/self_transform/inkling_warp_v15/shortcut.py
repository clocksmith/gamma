"""Two-port shortcut study in an isolated CPU inference session."""
from contextlib import contextmanager
from types import SimpleNamespace
from pathlib import Path
from time import perf_counter
import resource
import sys
import torch as t
from mask import rows, attach, Resident, emit, runtime, check, sha
from mediation import correction
from mixers import NAMES,normalize,fit,predict,encode,decode,diagnostic

FULL='full'


@contextmanager
def schedule(session,mode,p=None,tap=None):
    from run_policy import trie
    from stream12 import Shared
    s=session.serve
    n={FULL:3,'once':1}.get(mode,2)
    size=12+12*n
    api=s.api

    class History(Shared):
        def verify(self):
            check((self.k,self.c)==(size,4*size),'cache updates')
            check(len(self.kv)==size and len(self.history)==size*4,'history size')

    def prefill(seqs,lim):
        tree=trie(seqs)
        s.m.history=History(tree,seqs,lim)
        s.m.conv=s.m.history.conv
        s.m.dist=tree.dist
        z=s.forward(tree.ids,tree.ends)
        s.m.history.seal()
        s.m.dist=None
        return z,len(tree.ids)

    def verify():
        check(s.read.calls==[11,17]*n+[23],'projection trace')
        return dict(taps=s.read.calls.copy())

    def hidden(m,ids,progress=False):
        check(not progress and 0<len(ids)<=900 and m.dist.size(0)==len(ids),'positions')
        d=m.d
        h=api.rms(d['model.embed_tokens.weight'][ids].float())*d['model.embed_tokens.embed_norm.weight']
        states=[]
        qm=d['model.message_input.qm_query'].view(12,2,2304)
        kv=d['model.message_input.kv_query'].view(12,2,2304)
        for j in range(6):
            h=m.block(j,h,states,None)
        anchor=h,states.copy()
        check(len(states)==1,'prelude')
        hist=[]
        for visit in range(n):
            h,states=anchor[0],anchor[1].copy()
            for i in range(12):
                msg=None
                if visit:
                    msg=api.mix(hist[-1],t.cat([qm[i,:1],kv[i],qm[i,1:]]))
                h=m.block(6+i,h,states,msg)
                if i%6==5:
                    api.guard(32)
                    check(t.isfinite(h).all(),'core')
            check(len(states)==3 and states[1] is anchor[0],'ports')
            hist.append([states[-1],h])
        if tap is not None:
            tap(hist)
        if p is not None:
            x=normalize(t.stack(hist[0]+hist[1],dim=1))
            states[-1],h=predict(x,mode,p).unbind(1)
            states[-1],h=states[-1].contiguous(),h.contiguous()
        for j in range(18,24):
            h=m.block(j,h,states,None)
        check(len(states)==4 and t.isfinite(h).all(),'tail')
        return api.rms(api.mix(states+[h],d['model.final_input.query'])[0])*d['model.norm.weight']

    check('verify' not in vars(s.read) and 'prefill' not in vars(s) and not hasattr(s.m,'history'),'unclean')
    a,b=s.normal,s.faster
    try:
        s.normal=type('ShortDense',(a,),dict(hidden=hidden))
        s.faster=type('ShortDecode',(b,),dict(hidden=hidden))
        s.read.verify=verify
        s.prefill=prefill
        yield
    finally:
        s.normal,s.faster=a,b
        del s.read.verify,s.prefill
        check(not hasattr(s.m,'history'),'stale history')


def forced(session,items,mode,p=None,capture=False):
    from target_loss import trace
    from torch.nn.functional import cross_entropy
    pairs=[]
    errors=hits=count=0
    for j in range(0,len(items),4):
        tree,targets,total=trace(items[j:j+4])
        def save(hist):
            pairs.append(normalize(t.stack([v[tree.ends] for q in hist for v in q],dim=1)))
        with schedule(session,mode,p,save if capture else None):
            s=session.serve
            s.set([],False)
            try:
                s.m.conv,s.m.dist=tree.conv,tree.dist
                logits=s.forward(tree.ids,tree.ends)
                errors+=float(cross_entropy(logits,targets,reduction='sum'))
                hits+=int((logits.argmax(1)==targets).sum())
                count+=total
                del logits
            finally:
                s.clear()
    emit(event='forced',arm=mode,examples=len(items),hits=hits,tokens=count,nll=errors/count)
    if capture:
        z=t.cat(pairs)
        return z[:,:4],z[:,4:]


def fixture():
    x=t.randn(11,4,2304)
    y=x[:,:2].clone()
    p={k:fit(x,y,k) for k in NAMES[2:]}
    for k,w in p.items():
        key,program=decode(encode(k,w))
        check(key==k and t.equal(program,w),'round trip')
        check((predict(x,k,w)-y).abs().max()<.01,'fit')
    emit(event='fixture',**diagnostic(x,y,p))


def main(out,phase):
    check(phase in ('exit','fit','check'),'phase')
    runtime('st15_shortcut','development' if phase=='exit' else 'train,validation,development')
    tok=attach()
    examples=rows(tok,'dev')
    if phase=='check':
        fixture()
        return
    session=Resident(tok)
    with schedule(session,FULL):
        check(t.equal(session.probe(),session.ref),'full neutral')
    variants=NAMES[:2] if phase=='exit' else NAMES[2:]
    banks={}
    with correction(session,SimpleNamespace(changed=True)):
        ref=session.probe()
        with schedule(session,FULL):
            check(t.equal(session.probe(),ref),'full corrected')
        emit(event='equivalence',arms=variants,full=session.facts())
        if phase=='fit':
            start=perf_counter()
            train,val=rows(tok,'train'),rows(tok,'validation')
            x,y=forced(session,train,FULL,capture=True)
            for k in variants:
                banks[k]=fit(x,y,k)
            emit(event='fit',seconds=perf_counter()-start,**diagnostic(x,y,banks))
            x,y=forced(session,val,FULL,capture=True)
            emit(event='validation',**diagnostic(x,y,banks))
            forced(session,val,'twice')
    for mode in variants:
        data=encode(mode,banks.get(mode))
        path=out/(mode+'.rp')
        with path.open('xb') as f:
            f.write(data)
        k,p=decode(path.read_bytes())
        check(k==mode,'mode')
        emit(event='schedule',arm=k,bytes=len(data),sha=sha(data),visits=24 if k=='once' else 36)
        with correction(session,SimpleNamespace(changed=True)):
            if p is not None:
                forced(session,val,mode,p)
            with schedule(session,mode,p):
                emit(event='active',arm=k,**session.facts())
                session.decode(examples,k,out)
        session.verify(k,full=True)
    emit(event='complete',count=len(variants),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
