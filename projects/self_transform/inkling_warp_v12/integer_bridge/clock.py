"""Registered single-owner CPU switch clock. One isolated process per case."""
from __future__ import annotations
import hashlib,os,platform,resource,sys,json
from pathlib import Path
from holder import native,need,Grid,RAW,TAGS,ALL,read,load,tick,live,owner,digest,flat_target
from trajectory import schedule

CASES={'grid':(0,False),'embedded':(2,False),'stream':(1,False),
       'embedded-bf':(2,True),'stream-bf':(1,True)}


def register(o,sites,expected):
    registry={RAW:o.ref()}
    need(registry[RAW].hex()==expected['-1'],'source tree')
    def visit(state):
        start=tick()
        stamp=o.change(state)
        elapsed=tick()-start
        need(o.check(sites)==stamp==registry.setdefault(state,stamp) and
             stamp.hex()==expected[str(state)],'independent registry')
        return elapsed
    first=visit(0)
    for state in range(1,16):visit(state)
    visit(RAW if o.mode else 0)
    return registry,first


def execute(method,order):
    need(order in ['mac','first','second'],'order')
    mode,raw=CASES[method]
    cpu=order!='mac'
    start=tick()
    api=native()
    workers,bits=api.team(),api.width_fast()
    need((workers,bits)==((6,512) if cpu else (1,0)),'machine')
    sizes=os.stat(os.environ['GRID_LIB']).st_size
    names=[ALL[x] for x in schedule()]
    if not cpu:names=names[:10]
    sites=load('grouped.json')['sites']
    expected=load('checked-mac.json')['modes'][TAGS[mode]]['roots']
    f,files=live.packets()
    loaded=tick()
    w=read()
    arrived=tick()
    need(owner.flat(w)==flat_target(sites,RAW,mode),'original')
    o=Grid(api,w,f,mode,sites)
    need(owner.flat(w)==flat_target(sites,RAW,mode),'read-only proof')
    registry,init=register(o,sites,expected)
    del expected
    detail=o.detail()
    registered=tick()
    detail.update(decoder=sizes,registry=sum(map(len,registry.values())))
    entry=0
    if mode and not raw:
        t=tick()
        o.change(0,registry)
        entry=tick()-t
    if mode==0:entry=init
    need(o.pos==(RAW if raw else 0),'starting state')
    trace=hashlib.sha256()
    trace.update(registry[o.pos])
    events=[]
    for label in names:
        t=tick()
        state=RAW if raw and not label else live.tag(label)
        stamp=o.change(state,registry)
        elapsed=tick()-t
        events.append(elapsed)
        trace.update(stamp)
    t=tick()
    if mode and not raw:
        stamp=o.change(RAW,registry)
        exit_ns=tick()-t
        trace.update(stamp)
    else:exit_ns=0
    end=tick()
    final=owner.flat(w)
    need(o.pos==(RAW if mode else 0) and final==flat_target(sites,o.pos,mode),'exit')
    need(o.check(sites)==registry[o.pos],'independent final')
    checked=tick()
    return dict(arch=platform.machine(),threads=workers,width=bits,order=order,method=method,
                inputs=files,final=final,account=detail,load_ns=loaded-start,source_ns=arrived-loaded,
                prepare_ns=registered-arrived,entry_ns=entry,exit_ns=exit_ns,exit_check_ns=checked-end,
                elapsed_ns=checked-start,times=events,trace=trace.hexdigest(),true_source=bool(mode),
                peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1024 if cpu else 1))


if __name__=='__main__':print(json.dumps(execute(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
