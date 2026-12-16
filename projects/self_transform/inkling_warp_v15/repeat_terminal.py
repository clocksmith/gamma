"""Change the grouping of the same fitting examples, leaving the selected recipe fixed."""
from pathlib import Path
import sys
from time import perf_counter as now

from mask import attach,Resident,rows,runtime,emit,check,sha
from common import raw
from desk_serve import key
from tape import adjust,precompute,unpack,terminal
from tape_fit import fit,guard


def capture(f,y):
    return dict(n=len(y),features=sha(raw(f)),targets=sha(raw(y)),bytes=f.nbytes+y.nbytes)


def run(out):
    runtime('st15_repeat_terminal','train,validation,dev-prompts,retain')
    start=now()
    tok=attach()
    from target_loss import order
    train=rows(tok,'train')
    valid=rows(tok,'validation')
    dev=rows(tok,'dev')
    check([len(x) for x in (train,valid,dev)]==[16,4,16],'inputs')
    s=Resident(tok)
    validation=precompute(s,valid)
    emit(event='validation_set',**capture(*validation))
    for j in (1,2):
        name='order'+str(j)
        read=now()
        data=list(order(train,j,4))
        batches=[precompute(s,b) for b in data]
        emit(event='captured',arm=name,order=key(data),examples=key(train),batches=[capture(*x) for x in batches],
             seconds=now()-read,peak_kib=guard(start))
        s.verify(name+'capture',full=True)
        code=fit(s.model,'now',batches,validation,start)
        path=out/(name+'.bin')
        with path.open('xb') as f:f.write(code)
        b=path.read_bytes()
        check(b==code,'reread')
        state=unpack('now',b)
        with terminal(s,lambda x:adjust(x,state)):
            emit(event='active',arm=name,packet=sha(b),**s.facts())
            s.decode(dev,name,out)
        s.verify(name,full=True)
        check(now()-start<35*60,'wall')
    emit(event='complete',seconds=now()-start,peak_kib=guard(start))


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve())
