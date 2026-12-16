"""Shorter histories for old prompt tokens. Full depth on the suffix and all generated tokens."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as tick
from types import SimpleNamespace
import resource
import sys

import torch as t

from mask import check,emit,Resident,runtime,attach,source,sha,rows
from live import LIMIT,write,groups,raw
from mediation import correction
from shortcut import schedule
from history_share import expand,check_layout


@contextmanager
def read_prompt(run,seqs,passes,tail,compact=True):
    s=run.serve
    n=len(seqs)
    check(passes in (2,3) and tail in (1,4) and min(map(len,seqs))>tail,'input')
    mode='twice' if passes==2 else 'full'
    start=tick()
    with schedule(run,mode):
        s.set([],True)
        try:
            _,nodes=s.prefill([v[:-tail] for v in seqs],LIMIT+tail)
            h=s.m.history
        finally:
            s.clear()
    first=tick()
    if passes==2:
        h=expand(h,LIMIT+tail,compact)
    check(len(h.kv)==48 and len(h.history)==192,'history')
    full=48*h.kv[0].nbytes+sum(x.nbytes for x in h.history.values())
    full+=h.grid.nbytes+h.rows.nbytes+h.length.nbytes
    saving=0 if passes==3 or not compact else 12*2*n*8*(h.limit-LIMIT-tail)*128*4-8*n
    check(full-h.bytes()==saving,'cache accounting')
    s.set([],True)
    try:
        s.m.history=h
        s.m.conv=h.conv
        mid=tick()
        for i in range(-tail,0):
            z=s.advance(list(range(n)),[v[i] for v in seqs])
        check(h.length.tolist()==list(map(len,seqs)),'prompt lengths')
        info=dict(prefix=sum(map(len,seqs)),nodes=nodes,tail=n*tail,capacity=h.limit,
                  early_s=first-start,split_s=mid-first,suffix_s=tick()-mid,
                  early_blocks=nodes*(12+12*passes),suffix_blocks=n*tail*48,
                  allocated=h.bytes(),reference=full,bytes_saved=saving)
        yield z,info
    finally:
        s.clear()


def audit(run):
    seqs=[v[2] for v in run.keep[:3]]
    def result(compact):
        with read_prompt(run,seqs,2,4,compact) as (z,g):
            a=sha(raw(z))
            y=run.serve.advance([0,2],z[[0,2]].argmax(1).tolist())
            return a,sha(raw(y)),g
    a,b,c=result(True)
    p,q,d=result(False)
    check((a,b)==(p,q) and c['reference']==d['allocated'],'same answer, physical copy')
    emit(event='comparison',first=a,second=b,split=c['allocated'],copy=d['allocated'])


def facts(run,passes,tail):
    zs=[]
    for i in (0,8):
        with read_prompt(run,[v[2] for v in run.keep[i:i+8]],passes,tail) as (z,meta):
            zs.append(z)
    z=t.cat(zs)
    top=z.argmax(1)
    lost=[v[1] for i,v in enumerate(run.keep) if run.correct[i] and top[i]!=run.keys[i]]
    return dict(kept=15-len(lost),lost=lost,rms=float((z-run.ref).square().mean().sqrt()),
                top=top.tolist(),sha=sha(raw(z)))


def one(run,batch,passes,tail):
    from corpus import STOP
    keys=sorted(batch,key=lambda k:(len(batch[k]),k))
    seqs=[batch[k] for k in keys]
    with read_prompt(run,seqs,passes,tail) as (z,meta):
        first=sha(raw(z))
        start=tick()
        out=[[] for _ in keys]
        live=list(range(len(keys)))
        while live:
            for i,a in zip(live,z.argmax(1).tolist(),strict=True):
                out[i].append(a)
            live=[j for j,r in enumerate(out) if len(r)<LIMIT and r[-1]!=STOP]
            if live:
                z=run.serve.advance(live,[out[j][-1] for j in live])
        decode=tick()-start
        body={}
        for key,seq in zip(keys,out,strict=True):
            ended=seq[-1]==STOP
            check((ended or len(seq)==LIMIT) and STOP not in seq[:-1],'end')
            body[key]=dict(ended=ended,tokens=len(seq),
                           text=run.tok.decode(seq[:-1] if ended else seq,skip_special_tokens=False))
        return body,dict(n=len(keys),first_logits=first,decode_s=decode,emitted=sum(map(len,out)),**meta)


def main(out):
    start=tick()
    runtime('st15_frontier','dev-prompts,train-prompt-examples,retain')
    tok=attach()
    emit(event='plan',packet=sha(source()),fixture=check_layout())
    run=Resident(tok)
    audit(run)
    for arm in ('edit31','edit21','edit24','shot31','shot21','shot24'):
        p,k=map(int,arm[-2:])
        side=arm.startswith('edit')
        items=rows(tok,'dev',shots=not side)
        with correction(run,SimpleNamespace(changed=side)):
            emit(event='active',arm=arm,**facts(run,p,k))
            body={}
            begin=tick()
            for i,b in enumerate(groups(items)):
                a,info=one(run,b,p,k)
                body.update(a)
                emit(event='batch',arm=arm,index=i,**info)
            check(len(body)==16,'count')
            path=out/(arm+'.predictions')
            write(path,body)
            emit(event='decode',arm=arm,sha=sha(path.read_bytes()),seconds=tick()-begin)
        run.verify(arm,full=True)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20 and tick()-start<45*60,'budget')
    emit(event='complete',peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=tick()-start)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
