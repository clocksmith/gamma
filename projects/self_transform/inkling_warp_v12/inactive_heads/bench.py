"""Timing run after correctness on the same host. No reference matrix."""
from pathlib import Path
import os,json,sys,platform
import ctypes as c
import numpy as np
from shared import (native,library,fixtures,need,original,convert,pack_metadata,
                    writer,boundaries,dot,MIX,digest,now)

def profile_api(api):
    q=c.PyDLL(os.environ['MASK_LIB']+'.profile')
    q.trace_phase.argtypes=list(api.phase_change.argtypes)+[c.c_void_p,c.c_void_p]
    q.trace_phase.restype=c.c_int
    q.damaged_index.argtypes=[]
    q.damaged_index.restype=c.c_int
    need(q.damaged_index()==1,'immutable variant missed wrong fault')
    return q


def timed(o,known):
    motion=[]
    for dest in boundaries():
        start=now()
        got=o.move(dest)
        elapsed=now()-start
        need(known[dest]==got,'primary digest')
        motion.append([dest,elapsed,got.hex()])
    o.check()
    return motion


def trace(o,known,clock,cache):
    need(not cache or o.mode==1,'side only')
    start=now()
    pins=None
    if cache:
        o.side.setflags(write=False)
        pins=np.frombuffer(digest(o.offset)+digest(o.side),dtype='u1')
    setup=now()-start
    motion=[]
    table=np.zeros((7,8),'<u8')
    for dest in boundaries()[1:-1]:
        start=now()
        prev=o.pos
        need(prev is not None and 0<=prev<=7 and dest!=prev and o.ptr==o.w.ctypes.data,'profile boundary')
        o.pos=None
        code=clock.trace_phase(o.w,o.menu,o.sine,o.mode,prev,dest,*o.args,
                               None if pins is None else pins.ctypes.data,table.ctypes.data)
        need(code==0 and o.root.tobytes()==known[dest]==o.refs[dest],'profile digest')
        o.pos=dest
        elapsed=now()-start
        k=o.api.team()
        need(table[:k,2].sum()==216 and (table[:k,2]==216//k).all(),'thread work')
        motion.append(dict(target=dest,elapsed=elapsed,payload=int(table[6,0]),root=int(table[6,1]),
                           workers=table[:k,:4].tolist(),digest=o.root.tobytes().hex()))
    start=now()
    need(o.aux()==known[0][96:],'side bytes changed')
    if pins is not None:o.side.setflags(write=True)
    final=now()-start
    return dict(cache=cache,setup_ns=setup,recheck_ns=final,moves=motion)


def products(o,lib,x,known,ref):
    path=list(dict.fromkeys(boundaries()[:-1]))
    need(len(path)==8 and path[0]==o.pos==0,'coverage')
    results={}
    for i in path:
        if i:need(o.move(i)==known[i],'product state')
        for j,tag in enumerate(writer.holder.SITES):
            w,e=o.w[j],o.e[j]
            key=tag+'.'+writer.STATES[i]
            times=[]
            for n,seal,_ in ref[key]:
                v=x[:n]
                preliminary=dot(lib,w,e,o.mode,v)
                need(digest(preliminary).hex()==seal,'product prelude')
                del preliminary
                ns=[]
                for _ in range(3):
                    start=now()
                    y=dot(lib,w,e,o.mode,v)
                    ns.append(now()-start)
                    need(digest(y).hex()==seal,'dot mismatch')
                    del y
                times.append([n,seal,ns])
            results[key]=times
    return results


def run(order,prior):
    api=native()
    lib=library()
    clock=profile_api(api)
    need(api.team()==6==lib.readers() and api.phase_lanes()==16 and lib.wide16()==512,'CPU configuration')
    need(not hasattr(api,'admission_test'),'wrong build')
    ref=original()
    spec=convert(ref)
    x=fixtures()
    need(prior['input']==digest(x).hex(),'activations')
    w=writer.holder.read()
    full=writer.flat(w)
    data=dict(team=api.team(),lanes=api.phase_lanes(),platform=platform.machine(),fault=True,
              input=prior['input'],runs=[])
    for mode in order:
        tag=MIX[mode]
        print('start',tag,file=sys.stderr,flush=True)
        old=prior['modes'][tag]
        known={q:bytes.fromhex(h) for q,h in old['changes']}
        start=now()
        o=writer.Owner(api,w,mode,spec)
        reg=now()-start
        primary=timed(o,known)
        need(o.move(0)==known[0],'second entry')
        pack_metadata(o,ref)
        profile=trace(o,known,clock,False)
        immutable=trace(o,known,clock,True) if mode==1 else None
        observed=products(o,lib,x,known,old['products'])
        need(o.move(-1)==known[-1],'final return')
        o.check()
        need(writer.flat(w)==full and full==old['exit'],'input parity')
        data['runs'].append(dict(mode=tag,registry_ns=reg,proof_ns=o.prove_ns,primary=primary,
                           profile=profile,cached=immutable,products=observed,
                           storage=o.bytes(),exit=full))
        del o
    return data


if __name__=='__main__':
    need(sys.argv[1] in ['first','second'] and len(sys.argv)==3,'usage')
    receipt=writer.holder.load(sys.argv[2])
    print(json.dumps(run((2,1) if sys.argv[1]=='first' else (1,2),receipt),
                     sort_keys=True,separators=(',',':'),allow_nan=False))
