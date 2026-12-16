"""Keep both visits, compress the change to the score of each expert."""
from pathlib import Path
from time import perf_counter as tick
import sys
import math
from mask import check,runtime,emit,sha,attach,Resident,rows,HERE
from blend import bind,measure
from half_code import SOURCES,energy
from bits_code import encode,decode,MODES,GAINS
from smallfit import ceiling
from live import PROBES


def main(out,option=None):
    runtime('st15_bits','validation,dev-prompts,retain')
    start=tick()
    tok=attach()
    val=rows(tok,'validation')
    dev=rows(tok,'dev')
    run=Resident(tok)
    src=[(HERE/'receipts'/x).read_bytes() for x in SOURCES]
    choices=[(k,p) for k in MODES for p in GAINS]
    emit(event='study',sources=list(map(sha,src)),candidates=choices)
    with bind(run,([[0.]*128 for _ in range(24)],1.,1.)):
        base=run.facts()
        check(base['sha']==PROBES,'control')
        emit(event='zero',**base)
    if option is None:
        results=[]
        for i,c in enumerate(choices):
            trial=encode(src[0],*c)
            begin=tick()
            z=decode(trial)
            loss,hits,n=measure(run,val,z)
            check(math.isfinite(loss),'loss')
            emit(event='trial',index=i,mode=c[0],rule=c[1],packet=sha(trial),loss=loss,
                 hits=hits,tokens=n,seconds=tick()-begin,peak_kib=ceiling())
            results.append((loss,i))
        pick=min(results)[1]
        orders=(1,)
    else:
        pick=int(option)
        check(0<=pick<len(choices),'choice')
        orders=(2,3)
    run.verify('choose',full=True)
    emit(event='choice',index=pick,orders=orders)
    for num in orders:
        arm='bits'+str(num)
        begin=tick()
        packet=encode(src[num-1],*choices[pick])
        path=out/(arm+'.bin')
        with path.open('xb') as f:f.write(packet)
        z=decode(path.read_bytes())
        with bind(run,z) as trace:
            emit(event='active',arm=arm,packet=sha(packet),size=len(packet),energy=energy(z[0]),**run.facts())
            run.decode(dev,arm,out)
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,seconds=tick()-begin,peak_kib=ceiling(),**trace)
        check(tick()-start<20*60,'deadline')
    emit(event='complete',count=len(orders),seconds=tick()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),*sys.argv[2:])
