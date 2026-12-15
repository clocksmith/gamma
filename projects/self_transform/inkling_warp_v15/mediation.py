"""Compare expert choices and clamp on the same prefix. Development only."""
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import textwrap
from time import perf_counter

import torch as t
from mask import HERE, check, sha, emit, runtime, attach, Resident, source, rows
from sidecar import coefficients
from common import NAMES,raw
from live import LIMIT, groups, write

TRACE = [*range(6),*list(range(6,18))*3,*range(18,24)]


def instrument(api):
    # Only the locally pinned implementation can supply model source.
    body = api.src[api.src.index('    def moe('):api.src.index('    def block(')]
    start = '        prob = scores.gather(1, ids)'
    end = '        weight = 8 * prob / prob.sum(1, keepdim=True)'
    check(body.count(start)==1 and body.count(end)==1,'MoE signature')
    body = body.replace(start,'        ids = self.path.select(i, scores, ids, w)\n'+start)
    body = body.replace(end,end+'\n        weight = self.path.mix(i, weight)')
    space={}
    exec(compile(textwrap.dedent(body),'pinned-routing','exec'),vars(api),space)
    return space['moe']


@contextmanager
def routing(session,path):
    serve,m=session.serve,session.model
    check(not hasattr(m,'path') and serve.public is None,'busy')
    normal,faster=serve.normal,serve.faster
    try:
        m.path=path
        change=dict(moe=instrument(serve.api))
        serve.normal=type('TraceAll',(normal,),change)
        serve.faster=type('TraceStep',(faster,),change)
        yield
    finally:
        serve.normal,serve.faster=normal,faster
        del m.path


class Match:
    def __init__(self,mode):
        self.mode=mode
        self.samples=[]
        self.totals=t.zeros(48,4,dtype=t.long)
        self.start(False)

    def start(self,changed):
        if not changed:
            self.samples=[]
        else:
            check(self.position==48 and len(self.samples)==48,'base trace')
        self.position=0
        self.changed=changed

    def select(self,i,scores,ids,w):
        j=self.position
        check(TRACE[j]==i,'call')
        if not self.changed:
            self.samples.append([ids,None])
            return ids
        ref=self.samples[j][0]
        check(ref.shape==ids.shape and ids.size(1)==8,'paired rows')
        absent=~(ids[:,:,None]==ref[:,None,:]).any(2)
        self.totals[j]+=t.tensor([len(ids),(ref!=ids).any(1).sum(),absent.any(1).sum(),absent.sum()])
        return ids if self.mode=='natural' else ref

    def mix(self,i,weight):
        row=self.samples[self.position]
        self.position+=1
        if self.changed:
            return row[1] if self.mode=='both' else weight
        row[1]=weight
        return weight


@contextmanager
def correction(session,path):
    at=session.model.attention
    check('read' not in vars(at),'overlay')
    orig=at.read
    vec,scales=coefficients(source(),False)
    sites={k:f for f,k in enumerate(NAMES[:3])}
    def read(x,i,k):
        y=orig(x,i,k)
        if path.changed and k in sites:
            f=sites[k]
            col,row=vec[f]
            y.addr_(t.mv(x,col),row,alpha=scales[4*i+f])
        return y
    try:
        at.read=read
        yield
    finally:
        del at.read


def paired(session,path,b,reference,natural):
    from corpus import STOP
    serve,m=session.serve,session.model
    keys=sorted(b,key=lambda k:(len(b[k]),k))
    seqs=[b[k] for k in keys]
    serve.set([],True)
    start=perf_counter()
    try:
        saved=[]
        first=[]
        for changed in (False,True):
            path.start(changed)
            z,n=serve.prefill(seqs,LIMIT)
            first.append(sha(raw(z)))
            saved.append(m.history)
            del m.history
        check(first[0]==reference and path.position==48,'control prefill')
        if path.mode=="natural":
            check(first[1]==natural,"instrumentation")
        lines=[[int(i)] for i in z.argmax(1)]
        while True:
            idx=[i for i,v in enumerate(lines) if v[-1]!=STOP and len(v)<LIMIT]
            if not idx:
                break
            tokens=[lines[i][-1] for i in idx]
            for changed in (False,True):
                path.start(changed)
                m.history=saved[int(changed)]
                m.conv=m.history.conv
                z=serve.advance(idx,tokens)
                check(path.position==48,'route count')
            for i,k in zip(idx,z.argmax(1).tolist(),strict=True):
                lines[i].append(k)
        costs=[g.bytes() for g in saved]
        check(int(path.totals[:,0].min())==int(path.totals[:,0].max())==n+sum(map(len,lines))-len(lines),'all positions')
    finally:
        serve.clear()
    emit(event='paired',arm=path.mode,first=first,cache=costs,seconds=perf_counter()-start,
         nodes=n,emitted=sum(map(len,lines)),counts=path.totals.tolist())
    return {k:dict(text=session.tok.decode(v[:-1] if v[-1]==STOP else v,skip_special_tokens=False),
                   ended=v[-1]==STOP,tokens=len(v)) for k,v in zip(keys,lines,strict=True)}


def run(out):
    runtime('st15_mediation','dev-prompts.json')
    tok=attach()
    data=rows(tok,'dev')
    steps=list(groups(data))
    expected=[r['first_logits'] for r in map(json.loads,(HERE/'receipts/cpu01.jsonl').read_text().splitlines())
              if r['event']=='batch' and r['arm']=='base']
    check(len(steps)==len(expected)==2,'batches')
    from run import model
    instrument(model)
    if '--check' in sys.argv:
        return
    session=Resident(tok)
    original=[]
    # Compare uninstrumented and instrumented corrected logits, without using any targets.
    path=Match('natural')
    with correction(session,path):
        path.changed=True
        for b in steps:
            _,cost=session.serve.generate(b,limit=2)
            original.append(cost['first_logits'])
    emit(event='reference',hashes=original)
    for mode in ('natural','ids','both'):
        path=Match(mode)
        with routing(session,path),correction(session,path):
            path.start(False)
            check(session.facts()['sha']==sha(raw(session.ref)),'control probes')
            path.start(True)
            facts=session.facts()
            emit(event='active',arm=mode,**facts)
            pred={}
            for b,ref,z in zip(steps,expected,original,strict=True):
                path.totals.zero_()
                path.start(False)
                pred.update(paired(session,path,b,ref,z))
        f=out/(mode+'.predictions')
        write(f,pred)
        emit(event='decode',arm=mode,count=len(pred),sha=sha(f.read_bytes()))
        session.verify(mode,full=True)
    emit(event='complete',count=3)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve())
