"""First run on the locked corpus. No access to a trained complex packet or assessment records."""
from pathlib import Path
import time, gc
import torch as t
import backprop as bp
import protocol12 as plan
import factor12
from source12 import TASKS,need
from live12 import Session,record,message,packet,initials,optimize


def go():
    session=Session('trained')
    out=session.out
    base={}
    vectors={}
    for name in (*TASKS,'dev'):
        base[name],vectors[name]=session.read(name)
        message('probe',split=name)
    record(out/'base.json',base)
    external,raw=plan.controls(session.data,base,vectors)
    for task in TASKS:packet(out,'feature-'+task,raw[task])
    record(out/'external.json',external)
    del vectors
    for key,ctx in session.ctx.items():
        p=session.read('dev',context=ctx)[0]
        record(out/(key+'.json'),p)
        message('prompt',arm=key)
    # Evaluate no development input on trained weights until all four transports are fixed.
    m=session.m
    factors={}
    for task in TASKS:
        rows=session.data[task]
        start,adj,report=initials(m,rows,task)
        del adj
        record(out/(task+'-initial.json'),report)
        for version,rank,byte in [('float',4,False),('byte',2,True)]:
            key=version+'-'+task
            begin=time.perf_counter()
            learner=bp.LowRank(start,rank,byte)
            fit=optimize(m,session.rt,rows,task,version,learner)
            raw=factor12.pack(learner)
            fit['packet']=packet(out,key,raw)
            factors[key]=factor12.unpack(raw)
            for i,ab in learner.current().items():
                need(all(t.equal(a.view(t.int32),b.view(t.int32))
                         for a,b in zip(ab,factors[key][i],strict=True)),'loading changes factors')
            fit.update(total_s=time.perf_counter()-begin,
                       live_bytes=sum(z.nbytes for ab in factors[key].values() for z in ab))
            record(out/(key+'-fit.json'),fit)
            del learner
        del start
        gc.collect()
    for version in ('float','byte'):
        both=[]
        for task in TASKS:
            name=version+'-'+task
            both.append(factors[name])
            session.test(name,[factors[name]],task)
        session.test(version+'-joint',both)
    session.finish()


if __name__=='__main__':go()
