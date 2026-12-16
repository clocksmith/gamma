"""Separate the text of the first token from the history that produced it."""
from contextlib import contextmanager
from hashlib import sha256
from time import perf_counter
from pathlib import Path
import json
import re
import resource
import sys

import torch as t

from mask import attach,check,emit,runtime,rows,Resident,source,sha
from live import LIMIT,packet,groups,write
from visits import TRACE,scale,coefficients
from common import NAMES,raw


@contextmanager
def scheduled(session,arm,blob):
    """Leave the answer in the original cache. Change only incoming rows on the schedule."""
    at=session.model.attention
    check('read' not in vars(at) and 'verify' not in vars(at),'taken')
    read,verify=at.read,at.verify
    vec,g=coefficients(blob,False)
    counts=dict(calls=0,taps=0,edited=0,rows=0)
    target=None
    def see(x,i,name):
        nonlocal target
        y=read(x,i,name)
        if name in NAMES[:3]:
            slot,f=divmod(counts['taps'],3)
            check(i==TRACE[slot] and name==NAMES[f],'order')
            counts['taps']+=1
            if not slot and not f:
                counts['rows']+=len(x)
                cache=getattr(session.model,'history',None)
                if cache is not None and cache.tree is None:
                    indices=range(len(x)) if arm=='late' else []
                elif arm in ('marker','late'):
                    ends=cache.tree.ends if cache is not None else session.model.conv.__self__.ends
                    indices=sorted(set(ends))
                elif arm=='written':
                    indices=range(len(x))
                else:
                    check(arm in ('literal','header'),'arm')
                    indices=[]
                target=t.tensor(list(indices),dtype=t.long)
                counts['edited']+=len(target)
            a=scale('e101',slot,f)*g[4*i+f]
            if a and len(target):
                col,row=vec[f]
                if len(target)==len(y):
                    y.addr_(t.mv(x,col),row,alpha=a)
                else:
                    y.index_copy_(0,target,y.index_select(0,target).addr_(t.mv(x[target],col),row,alpha=a))
        return y
    def finish():
        q=verify()
        check(counts['taps']==144,'incomplete forward')
        counts['calls']+=1
        counts['taps']=0
        return q
    try:
        at.read,at.verify=see,finish
        yield counts
        check(counts['calls'] and not counts['taps'],'unfinished')
    finally:
        del at.read,at.verify


def prefix(cache,early):
    # Earlier KV entries and the two still-visible earlier convolution rows.
    h=sha256()
    for slot in range(48):
        buf=cache.kv[slot]
        for j,n in enumerate(cache.length.tolist()):
            h.update(raw(buf[:,j,:,:n-int(early)].contiguous()))
    for slot in range(192):
        h.update(raw(cache.history[slot][:,int(early):].contiguous()))
    return h.hexdigest()


def one(run,batch,starts):
    from corpus import STOP
    s=run.serve
    keys=sorted(batch,key=lambda k:(len(batch[k]),k))
    seqs=[batch[k] for k in keys]
    s.set([],True)
    try:
        start=perf_counter()
        z,n=s.prefill(seqs,LIMIT)
        pre=perf_counter()-start
        first=sha(raw(z))
        cache=s.m.history
        before=prefix(cache,True)
        after=prefix(cache,False)
        mid=perf_counter()
        pred=[[] for _ in keys]
        live=list(range(len(keys)))
        while live:
            for i,y in zip(live,z.argmax(1).tolist(),strict=True):
                forced=starts[keys[i]]
                step=len(pred[i])
                pred[i].append(forced[step] if step<len(forced) else y)
            live=[i for i,q in enumerate(pred) if q[-1]!=STOP and len(q)<LIMIT]
            if live:
                z=s.advance(live,[pred[i][-1] for i in live])
        decode=perf_counter()-mid
        body={}
        for key,out in zip(keys,pred,strict=True):
            ended=out[-1]==STOP
            check((ended or len(out)==LIMIT) and STOP not in out[:-1],'length')
            body[key]=dict(text=run.tok.decode(out[:-1] if ended else out,skip_special_tokens=False),
                           ended=ended,tokens=len(out))
        details=dict(first=first,prior=before,history=after,nodes=n,issued=sum(map(len,pred)),
                     specified=sum(len(starts[k]) for k in keys),beginnings=[p[0] for p in pred],
                     prefill=pre,decode=decode,cache=cache.bytes())
    finally:
        s.clear()
    return body,details


def main(out):
    runtime('st15_onset','dev-prompts,retain')
    t0=perf_counter()
    tok=attach()
    prompts=packet('dev')
    items=rows(tok,'dev')
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    fn=enc('fn')
    check(len(fn)==1 and len(items)==16,'cases')
    headers={}
    for p in prompts:
        m=re.match(r'Write a Hemlock function named ([a-zA-Z_][a-zA-Z_0-9]*) with integer parameters a and b in that order\.',p['prompt'])
        check(m,'parse user declaration')
        head=enc('fn '+m[1]+'(a, b) {')
        check(head[:1]==fn and len(head)<20,'header')
        headers[p['id']]=head
    blob=source()
    emit(event='plan',fn=fn[0],packet=sha(blob))
    run=Resident(tok)
    for arm in ('literal','header','written','marker','late'):
        forced={k:head if arm=='header' else (fn if arm=='literal' else []) for k,head in headers.items()}
        with scheduled(run,arm,blob) as use:
            emit(event='active',arm=arm,**run.facts())
            facts=use['edited']
            body={}
            for j,b in enumerate(groups(items)):
                texts,info=one(run,b,forced)
                body.update(texts)
                emit(event='batch',arm=arm,index=j,**info)
            check(len(body)==16,'coverage')
            file=out/(arm+'.predictions')
            write(file,body)
            emit(event='decode',arm=arm,sha=sha(file.read_bytes()),positions=use['edited']-facts,**use)
        run.verify(arm,full=True)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20 and perf_counter()-t0<30*60,'budget')
    emit(event='complete',seconds=perf_counter()-t0,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
