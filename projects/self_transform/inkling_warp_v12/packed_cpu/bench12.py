"""One matrix set and four hops per round. No blind data, weight copy or duration exclusion."""
from __future__ import annotations
import json,sys,os,gc,time,platform,resource
import numpy as np
import checked as f
import program12 as cl
from test_packed import fixture,make,reference


def sequence(a,b):
    return [[a],[a,b],[b],[],[b],[b,a],[a],[]]


def bench(w,path,a,b,identity):
    config=f.flat_program((a,b))
    clock=time.perf_counter
    table=sequence(a,b)
    flat=cl.anchors(w)
    roots,generation_s=reference(w,path,table)
    tick=clock()
    engine=f.Checked(w,path,roots,full_check=True)
    init_s=clock()-tick
    cl.require(engine.orig==flat,'oracle damaged starter')
    logs=[]
    for i in range(25):
        outer=[True,False] if not i%2 else [False,True]
        start=0 if not i%2 else 4
        for trusted in outer:
            engine.full=trusted
            for j,q in enumerate(table[start:start+4]):
                zero=time.perf_counter_ns()
                stats=engine.move(q)
                stats['total_call_ns']=time.perf_counter_ns()-zero
                logs.append(dict(iteration=i,step=j,full=trusted,**stats))
    cl.require(engine.final()==flat,'root')
    return dict(source=identity,packet_sha=config,lengths=[len(a),len(b)],leaf_rows=f.CHUNK,
        roots=[dict(order=list(t),digest=h) for t,h in roots.items()],startup=flat,final=engine.orig,
        oracle_s=generation_s,init_s=init_s,events=logs,api=engine.vector,arch=platform.machine(),
        threads=int(os.environ.get('OMP_NUM_THREADS','1')),bytes=sum(x.nbytes for x in w.values()),
        leaf_bytes=sum(x.nbytes for x in engine.parts.values()),peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        peak_units='bytes' if sys.platform=='darwin' else 'KiB')


def inputs():
    r=np.random.default_rng(454527)
    w={k:fixture(r,cl.H) for k in (11,17,23)}
    def packet():return cl.encode([make(r,k,1,3,1,limit=28) for k in w])
    a,b=packet(),packet()
    return w,a,b


if __name__=='__main__':
    matrix,a,b=inputs()
    gc.collect()
    data=bench(matrix,os.environ['LIFT'],a,b,'generated')
    print(json.dumps(data,indent=1,sort_keys=True,allow_nan=False))
