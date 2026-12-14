"""Correctness run only. Every live state must have the reference flat SHA and tree."""
from __future__ import annotations
import json,sys,platform
from pathlib import Path
from holder import ALL,RAW,Grid,TAGS,native,read,need,load,owner,live,flat_target,tick,digest


def schedule():
    path=Path('../narrow_merge/schedule.json')
    need(digest(path.read_bytes()).hex()=='848f0f79b7749f66ea34a666523dee2c5da2d310d7cb664180303271a595d1bd','schedule')
    s=[live.tag(k) for k in load(path)]
    need(len(s)==100 and set(s)==set(range(16)) and s[-1]==0 and s.count(0)==10 and
         sum(a==7 and b==6 for a,b in zip(s,s[1:]))==6,'schedule counts')
    return s


def run():
    api=native()
    sites=load('grouped.json')['sites']
    f,files=live.packets()
    s=schedule()
    w=read()
    before=owner.flat(w)
    need(before==flat_target(sites,RAW,2),'original')
    result=dict(packets=files,source=before,host=platform.machine(),threads=api.team(),vector=api.width_fast(),
                path=[ALL[i] for i in s],modes={})
    for mode in (2,1,0):
        need(owner.flat(w)==before,'same source')
        o=Grid(api,w,f,mode,sites)
        need(owner.flat(w)==before,'no registration writes')
        registry={RAW:o.ref()}
        path=[0]+s+([RAW] if mode else [])
        for idx,state in enumerate(path):
            start=tick()
            stamp=o.change(state)
            elapsed=tick()-start
            need(o.check(sites)==stamp==registry.setdefault(state,stamp),'direct and recursive agreement')
            if idx%25==0:print(TAGS[mode],idx,file=sys.stderr,flush=True)
        need(len(registry)==17,'registry')
        need((before==owner.flat(w))==bool(mode),'scope of restoration')
        # Deliberate failing digest poisons the owner. Only the irreversible
        # control has no further use at this point.
        if not mode:
            try:o.change(1,{1:bytes(128)})
            except ValueError as err:need(str(err)=='verification failed' and o.pos is None,'poison')
            else:raise ValueError('corruption guard')
        result['modes'][TAGS[mode]]=dict(**o.detail(),moves=len(s),checked=len(path),
                   final_bf16=bool(mode),last_commit_ns=elapsed,roots={k:v.hex() for k,v in registry.items()})
        del o
    return result


if __name__=='__main__':
    need(sys.argv[1:]==['--stream'],'stream mode')
    print(json.dumps(run(),sort_keys=True,indent=1,allow_nan=False))
