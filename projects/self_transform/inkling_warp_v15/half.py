"""One original and one norm-matched intervention in each feedback visit."""
from time import perf_counter as tick
import sys
from pathlib import Path
from mask import check,sha,emit,runtime,attach,rows,Resident,HERE
from smallfit import ceiling
from blend import bind
from half_code import SOURCES,ARMS,encode,decode
from offset_code import encode as full
from live import PROBES


def main(out,phase):
    runtime('st15_half','dev-prompts,retain')
    begin=tick()
    order={'first':(1,),'repeat':(2,3)}[phase]
    emit(event='study',orders=order,arms=ARMS)
    tasks=HERE/'receipts'
    for i,ref in enumerate(('blend01_calibrated.bin','orders01_logit2.bin')):
        check(full((tasks/SOURCES[i]).read_bytes(),1.5,1.5)==(tasks/ref).read_bytes(),'assumption')
    run=Resident(attach())
    prompts=rows(run.tok,'dev')
    with bind(run,([[0.]*128 for _ in range(24)],1.5,1.5)):
        q=run.facts()
        check(q['sha']==PROBES,'reference')
        emit(event='zero',**q)
    run.verify('zero',full=True)
    for j in order:
        start=tick()
        source=(tasks/SOURCES[j-1]).read_bytes()
        for kind in ARMS:
            a=kind+str(j)
            t0=tick()
            path=out/(a+'.bin')
            with path.open('xb') as f:f.write(encode(source,kind))
            data=path.read_bytes()
            p=decode(data)
            with bind(run,p) as stats:
                facts=run.facts()
                emit(event='active',arm=a,source=sha(source),packet=sha(data),gain=p[1],bytes=len(data),**facts)
                run.decode(prompts,a,out)
            run.verify(a,full=True)
            emit(event='closed',arm=a,**stats,seconds=tick()-t0,peak_kib=ceiling())
            check(tick()-start<1200,'time per order')
    emit(event='complete',count=4*len(order),seconds=tick()-begin,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
