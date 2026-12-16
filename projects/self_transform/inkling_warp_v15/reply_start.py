"""Exact base history, explicit declaration, and a correction only on outgoing inputs."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
import re
import sys

from mask import HERE, Resident, attach, check, emit, rows, runtime, sha, source
from onset import groups, one, packet, write
from visits import activate
from value import value
from width import memory


@contextmanager
def outgoing(run, install):
    """Apply a program during incremental input only. Preserve every original prompt call."""
    service=run.serve
    step=service.advance
    check('advance' not in vars(service),'occupied')
    stats=dict(steps=0,applications=0,inputs=0)
    def wrapper(indices,tokens):
        check(len(tokens)==len(indices)>0,'active lanes')
        with install() as cost:
            y=step(indices,tokens)
        check(cost['calls']==1,'partial step')
        stats['applications']+=cost['corrected']
        stats['inputs']+=len(indices)
        stats['steps']+=1
        return y
    try:
        service.advance=wrapper
        yield stats
    finally:
        del service.advance


def main(out):
    start=perf_counter()
    runtime('st15_reply_start','dev-prompts,retain')
    tok=attach()
    encode=lambda s:tok.encode(s,add_special_tokens=False).ids
    fn=encode('fn')
    check(len(fn)==1,'literal')
    prompts=packet('dev')
    items=rows(tok,'dev')
    headers={}
    for p in prompts:
        m=re.match(r'Write a Hemlock function named ([a-zA-Z_][a-zA-Z_0-9]*) with integer parameters a and b in that order\.',p['prompt'])
        check(m,'declaration')
        begin=encode('fn '+m[1]+'(a, b) {')
        check(begin[:1]==fn and len(begin)<20,'prefix')
        headers[p['id']]=begin
    q=source()
    v=(HERE/'value.bin').read_bytes()
    check(sha(v)=='f6ea5241924c2780053bbf6ce4d514d3ba0a3d837ec6beed78403b19d8cc3fc4','value packet')
    emit(event='plan',value=sha(v),e101=sha(q),fn=fn[0],prefix=sum(map(len,headers.values())))
    run=Resident(tok)
    configs={'small':lambda:value(run,v),'full':lambda:activate(run,'e101',q)}
    for mode,setting in [('small','header'),('full','header'),('full','fn'),('small','fn')]:
        arm=mode+setting
        begin=perf_counter()
        forced=headers if setting=='header' else {k:fn for k in headers}
        with outgoing(run,configs[mode]) as costs:
            facts=run.facts()
            check(costs['steps']==0 and facts['rms']==0,'fact boundary')
            emit(event='active',arm=arm,**facts)
            body={}
            for j,b in enumerate(groups(items)):
                answers,stats=one(run,b,forced)
                body.update(answers)
                emit(event='batch',arm=arm,index=j,**stats)
            result=out/(arm+'.predictions')
            check(len(body)==16 and costs['inputs']==sum(r['tokens']-1 for r in body.values()),'coverage')
            check(costs['applications']==(48 if mode=='small' else 108)*costs['steps'],'applications')
            write(result,body)
            emit(event='decode',arm=arm,sha=sha(result.read_bytes()),**costs)
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,peak=memory(),elapsed=perf_counter()-begin)
        check(perf_counter()-start<24*60,'time')
    emit(event='complete',seconds=perf_counter()-start,peak=memory())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
