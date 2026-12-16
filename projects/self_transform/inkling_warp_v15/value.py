"""Only one learned template, with the same scaled integer factors as the full reference."""
from contextlib import contextmanager
from pathlib import Path
import math
import sys
import resource
from time import perf_counter as tick
import torch as t

from mask import HERE,check,emit,runtime,attach,Resident,rows,sha
from common import NAMES
from value_code import load


@contextmanager
def value(run,data,timed=False):
    out,inp,gain=load(data)
    row,col=[t.frombuffer(bytearray(b),dtype=t.int8).float() for b in (out,inp)]
    att=run.model.attention
    check('read' not in vars(att) and 'verify' not in vars(att),'occupied')
    read,verify=att.read,att.verify
    slots=[*range(6),*list(range(6,18))*3,*range(18,24)]
    per=36 if timed else 48
    n=dict(slot=0,corrected=0,calls=0,applications=0)
    def on(x,i,name):
        y=read(x,i,name)
        if name==NAMES[2]:
            r=n['slot']
            check(r<48 and slots[r]==i,'value visits')
            n['slot']+=1
            if timed and 18<=r<30:return y
            a=gain[i]/(1<<38)
            if timed and 6<=r<42:a*=math.sqrt(1.5)
            y.addr_(t.mv(x,col),row,alpha=a)
            n['corrected']+=1
            n['applications']+=len(x)
        return y
    def end():
        result=verify()
        check(n['slot']==48,'partial program')
        n['slot']=0
        n['calls']+=1
        return result
    try:
        att.read,att.verify=on,end
        yield n
        check(n['calls']>0 and not n['slot'] and n['corrected']==per*n['calls'],'count')
    finally:
        del att.read,att.verify


def main(out):
    runtime('st15_value','dev-prompts,retain,value.bin')
    start=tick()
    tok=attach()
    data=rows(tok,'dev')
    p=(HERE/'value.bin').read_bytes()
    check(sha(p)=='f6ea5241924c2780053bbf6ce4d514d3ba0a3d837ec6beed78403b19d8cc3fc4','digest')
    emit(event='value',packet=sha(p),bytes=len(p),factors=3328*4,gains=24)
    run=Resident(tok)
    for arm in ('plain','timed'):
        with value(run,p,arm=='timed') as count:
            emit(event='active',arm=arm,**run.facts())
            run.decode(data,arm,out)
        run.verify(arm,full=True)
        emit(event='uses',arm=arm,**count)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20 and tick()-start<18*60,'budget')
    emit(event='complete',peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=tick()-start)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
