"""Replay the three captured families. Record separate direction programs after the replay."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter as tick
import torch as t

from cue import trace,make,analyze
from common import raw
from mask import HERE,check,runtime,emit,attach,Resident,source,sha
from sidecar import coefficients
from mediation import TRACE
import directions as di


def main(out):
    runtime('st15_cue','dev-prompts,train-for-shots')
    start=tick()
    tok=attach()
    s=Resident(tok)
    old=list(map(json.loads,(HERE/'receipts/cue01.jsonl').read_bytes().splitlines()))
    identities={a['kind']:a['digest'] for a in old if a['event']=='trace'}
    saved={r['family']:r for r in old if r['event']=='bound'}
    vec,_=coefficients(source(),False)
    check(len(vec)==4 and [v.numel() for _,v in vec]==[*di.SHAPE,128] and
          tuple(TRACE)==di.TRACE,'layout')
    values={}
    for kind in ('plain','examples','cycle','repeat'):
        inp=make(tok,'examples' if kind=='repeat' else kind)
        y=trace(s,inp)
        sig=[sha(raw(v.contiguous())) for v in y]
        check(identities[kind]==sig,'previous trace')
        values[kind]=y
        emit(event='trace',kind=kind,digest=sig,tokens=sum(len(q['ids']) for q in inp),
             shapes=[list(v.shape) for v in y])
    for name,a,b in [('prompt','examples','plain'),('mismatch','cycle','plain'),('pairing','examples','cycle')]:
        for f,(_,r),u,v,j in zip('QKV',vec[:3],values[a],values[b],range(3),strict=True):
            entry=analyze(u-v,r,151921+j)
            if name=='prompt':
                check(all(abs(n-saved[f][k])<=1.e-9*max(1,abs(n)) for k,n in entry.items()),'prior ceiling')
            emit(event='bound',comparison=name,family=f,**entry)
    s.verify('cue',full=True)
    contrasts={k:[x-y for x,y in zip(values[a],values[b],strict=True)]
               for k,a,b in [('prompt','examples','plain'),('mismatch','cycle','plain'),('pairing','examples','cycle')]}
    for k,y in contrasts.items():
        first=[q[:8].clone() for q in y]
        second=[q[8:] for q in y]
        before=tick()
        mean=[q.double().mean(0).float() for q in first]
        emit(event='fit',contrast=k,method='mean',size=983040,train=di.projection(first,mean),
             test=di.projection(second,mean),seconds=tick()-before)
        for m in (*di.KINDS,*di.EXTRA):
            encode,decode=((di.encode,di.decode) if m in di.KINDS else
                           (di.encode_sparse,di.decode_sparse))
            before=tick()
            p=encode(first,m)
            check(p==encode(first,m),'encoding instability')
            target=out/(k+'_'+m+'.bin')
            with target.open('xb') as fp:fp.write(p)
            val=decode(target.read_bytes())
            check(p==target.read_bytes(),'transport')
            emit(event='fit',contrast=k,method=m,size=len(p),packet=sha(p),
                 train=di.projection(first,val),test=di.projection(second,val),
                 prompt=di.projection([q[8:] for q in contrasts['prompt']],val),seconds=tick()-before)
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    check(peak<52*2**20 and tick()-start<20*60,'budget')
    emit(event='complete',seconds=tick()-start,peak_kib=peak)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
