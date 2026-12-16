"""Measure real, finite responses to balanced and single visit inputs."""
from contextlib import contextmanager
import math
import resource
from time import perf_counter
import torch as t

from mask import attach,check,emit,Resident,rows,runtime,sha,source
from sidecar import coefficients
from common import raw
from live import groups
from mediation import TRACE

MODES=dict(first=[1,0,0],second=[0,1,0],third=[0,0,1],difference=[1,-1,0],curve=[1,-2,1])


def unit(v):
    return t.nn.functional.normalize(t.tensor(v,dtype=t.float32),dim=0)


@contextmanager
def perturb(s,vector,strengths):
    original=s.serve.normal
    record=dict(calls=0,points=0,square=0.,messages=0)
    def block(m,i,h,states,msg):
        slot=record['calls']%48
        check(i==TRACE[slot] and ((msg is None)==(not 18<=slot<42)),'execution order')
        record['calls']+=1
        if msg is not None:
            check(len(msg)==4,'unrolled gates')
            record['messages']+=1
        if i==12:
            visit=(slot-12)//12
            if vector is None:
                if visit==0:
                    record['points']+=h.numel()
                    record['square']+=float(h.double().square().sum())
            else:
                h=h+strengths[visit]*vector
        return original.block(m,i,h,states,msg)
    try:
        s.serve.normal=type('Pulse',(original,),dict(block=block))
        yield record
    finally:
        s.serve.normal=original


def panel(s,xs,vector,strengths):
    with perturb(s,vector,strengths) as stats:
        a=s.probe()
        b=t.cat([s.serve.full(q,[]) for q in xs])
    check(stats['calls']==48*(1+len(xs)) and stats['messages']==24*(1+len(xs)),'graph')
    return (a,b),stats


def main():
    runtime('st15_pulse','train-prompts.json,dev-prompts.json,retain.json')
    tok=attach()
    start=perf_counter()
    s=Resident(tok)
    train=rows(tok,'train')[:2]
    with perturb(s,None,None) as calibration:
        s.serve.full([q['ids'] for q in train],[])
    mag=.02*math.sqrt(2304*calibration['square']/calibration['points'])
    dev=[list(b.values()) for b in groups(rows(tok,'dev'))]
    z,stats=panel(s,dev,None,None)
    check(t.equal(z[0],s.ref) and len(z[1])==16,'baseline')
    zero,_=panel(s,dev,t.zeros(2304),unit(MODES['curve']))
    check(all(t.equal(x,y) for x,y in zip(z,zero)),'zero intervention')
    hashes=lambda qs:[sha(raw(q.contiguous())) for q in qs]
    emit(event='zero',norm=mag,hashes=hashes(z),slots=stats['calls'],messages=stats['messages'])
    vec,_=coefficients(source(),False)
    q=vec[0][0]
    rng=t.Generator().manual_seed(155009)
    for label,u in [('query',q),('isotropic',t.randn(2304,generator=rng))]:
        v=u*(mag/u.norm())
        responses=[]
        start1=perf_counter()
        for k,values in MODES.items():
            y,_=panel(s,dev,v,unit(values))
            d=t.cat([(y[0]-z[0])[s.correct],y[1]-z[1]]).flatten(1).double()
            responses.append(d)
            emit(event='response',arm=label,mode=k,logits=hashes(y),vector=sha(raw(v)),
                 energy=d.square().mean(1).tolist(),
                 kept=int(((y[0].argmax(1)==s.keys)&s.correct).sum()),
                 changed=int((y[1].argmax(1)!=z[1].argmax(1)).sum()))
        if label=='query':
            repeat,_=panel(s,dev,v,unit(MODES['curve']))
            check(hashes(repeat)==hashes(y),'repeat')
            emit(event='repeat',hashes=hashes(repeat))
        for scope,sl in [('facts',slice(15)),('coding',slice(15,None))]:
            a=t.stack([r[sl].reshape(-1) for r in responses])
            gram=a@a.T/a.shape[1]
            emit(event='geometry',arm=label,scope=scope,gram=gram.tolist())
        del a,responses,d
        s.verify(label,full=True)
        emit(event='timing',arm=label,seconds=perf_counter()-start1)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20,'memory')
        check(perf_counter()-start<3600,'limit')
    emit(event='complete',count=10,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         seconds=perf_counter()-start)


if __name__=='__main__':
    main()
