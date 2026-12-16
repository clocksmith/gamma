"""How many native task decisions are still reachable under fact-order constraints?"""
from pathlib import Path
from time import perf_counter as now
import resource
import sys
import numpy as np
import torch as t

from mask import check, runtime, emit, attach, Resident, rows, sha
from common import raw
from live import PROBES, packet, groups
from protection import Capture, BIAS
from mediation import routing, TRACE
from programs import packet as frame, unpack, bind
from gaps import choices, hist, bounds, flips, STEP, fixtures


def contexts(tok,n):
    from corpus import PREFACE, USER, END, MODEL
    train=packet('train',True)
    prefix=PREFACE+''.join(USER+q['prompt']+END+MODEL+train[q['id']]+END
                           for q in packet('train')[:n])
    result=[]
    for r in packet('dev'):
        text=prefix+USER+r['prompt']+END+MODEL
        result.append(dict(case=r['id'],ids=tok.encode(text,add_special_tokens=False).ids))
    if n in (0,4):
        check(result==rows(tok,'dev',shots=(n==4)),'prefix template')
    return result


def record(session,examples=None):
    from run_policy import trie
    c=Capture()
    logits=[]
    with routing(session,c):
        if examples is None:
            logits.append(session.probe())
        else:
            s=session.serve
            for b in groups(examples):
                p=trie(list(b.values()))
                s.set([],False)
                try:
                    s.m.dist,s.m.conv=p.dist,p.conv
                    logits.append(s.forward(p.ids,p.ends))
                finally:
                    s.clear()
    z=t.cat(logits)
    check(len(z)==16 and bool(t.isfinite(z).all()),'trace')
    check(len(c.route)==48*len(logits),'slots')
    data=[(np.vstack(c.activation[i::48]),np.vstack(c.route[i::48])) for i in range(48)]
    return data,sha(raw(z)),c.fingerprint()


def main(out):
    runtime('st15_flex','retain,dev-prompts,train-for-shots')
    start=now()
    emit(event='fixture',programs=fixtures())
    tok=attach()
    session=Resident(tok)
    f,root,digest=record(session)
    check(root==PROBES,'fact inputs')
    emit(event='protect',logits=root,orders=digest,questions=len(session.keep))
    biases=[session.model.layers[i][BIAS].numpy() for i in TRACE]
    clocks=[]
    cert={}
    for j,(x,y) in enumerate(f):
        b=biases[j]
        begin=now()
        if 18<=j<42:
            cert[j]=bounds(x,b,y)
            clocks.append(now()-begin)
        emit(event='slot',where='facts',slot=j,n=len(y),**hist(x,b,y))
    tables=[]
    for n in (0,1,2,4):
        task,ref,orders=record(session,contexts(tok,n))
        emit(event='prompts',where=str(n),logits=ref,orders=orders,questions=16)
        for j,(x,y) in enumerate(task):
            b=biases[j]
            common=choices(x,b+np.float32(STEP))
            study=dict(n=len(y))
            if j in cert:
                study,v=flips(x,b,y,cert[j])
                if not n:
                    tables.append(v)
            emit(event='slot',where=str(n),slot=j,common_order=int((common!=y).any(1).sum()),
                 **study,**hist(x,b,y))
    codes=np.stack(tables)/STEP
    check(codes.shape==(24,128) and np.array_equal(codes,codes.astype(np.int8)),'format')
    blob=frame('intbias',codes.astype(np.int8).tobytes()+np.full(24,-11,'<i2').tobytes())
    with (out/'witness.bin').open('xb') as h:
        h.write(blob)
    program=unpack((out/'witness.bin').read_bytes(),'intbias',3)
    check(all(np.array_equal(program[i+18].numpy(),q) for i,q in enumerate(tables)),'program replay')
    hits=[]
    def trace(slot,ids):
        hits.append(ids.to(t.uint8).numpy())
    with bind(session,'intbias',program,trace=trace):
        facts=session.facts()
    check(len(hits)==48 and all(np.array_equal(v,f[i][1]) for i,v in enumerate(hits)),'protection')
    check(facts['sha']==root and facts['kept']==15,'protected logits')
    emit(event='witness',packet=sha(blob),size=len(blob),words=int((codes!=0).sum()),
         compile=sum(clocks),orders=sha(b''.join(v.tobytes() for v in hits)),**facts)
    session.verify('certificate',full=True)
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    check(now()-start<25*60 and peak<52*2**20,'limit')
    emit(event='complete',seconds=now()-start,peak_kib=peak)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
