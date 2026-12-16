"""Two conditional replications of the router-logit fit and calibration."""
from pathlib import Path
import sys
from time import perf_counter as tick
from mask import HERE,check,sha,runtime,emit,rows,attach,Resident
from smallfit import learn,digest,check_inputs,ceiling
from blend import measure,bind
from offset_code import encode
from factors import GRID,decode,encode as original


def select(run,val,start,arm):
    results=[]
    for i,(a,b) in enumerate(GRID):
        blob=encode(start,a,b)
        begin=tick()
        loss,hits,n=measure(run,val,decode(blob))
        emit(event='grid',arm=arm,index=i,order=a,blend=b,packet=sha(blob),loss=loss,
             hits=hits,total=n,seconds=tick()-begin,peak_kib=ceiling())
        results.append((loss,i,blob))
    return min(results)[2]


def store(out,name,packet):
    file=out/(name+'.bin')
    with file.open('xb') as f:f.write(packet)
    check(file.read_bytes()==packet,'persistence')
    return file.read_bytes()


def main(out):
    runtime('st15_orders','train,validation,dev-prompts,retain')
    begin=tick()
    origin=(HERE/'receipts/router01_logit1.bin').read_bytes()
    check(all(encode(origin,*g)==original(origin,*g) for g in GRID),'quantizer parity')
    emit(event='study',inputs=check_inputs(),origin=sha(origin),arms=['logit2','logit3'])
    tok=attach()
    tr,val,dev=(rows(tok,k) for k in ('train','validation','dev'))
    check((len(tr),len(val),len(dev))==(16,4,16),'data')
    run=Resident(tok)
    root=digest(run.weights)
    for arm in ('logit2','logit3'):
        start=tick()
        kind,orig,visits=learn(run,arm,tr,val,root)
        check(kind=='logit' and visits==3,'fit')
        packet=select(run,val,store(out,arm+'float',orig),arm)
        run.verify(arm+'fit',full=True)
        attach0=tick()
        config=decode(store(out,arm,packet))
        with bind(run,config) as stats:
            install=tick()-attach0
            emit(event='active',arm=arm,order=config[1],blend=config[2],packet=sha(packet),
                 bytes=len(packet),setup=install,**run.facts())
            run.decode(dev,arm,out)
            end=tick()
        undo=tick()-end
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,**stats,seconds=tick()-start,undo=undo,verify=tick()-end-undo,
             peak_kib=ceiling())
        check(tick()-begin<75*60,'deadline')
    emit(event='complete',count=2,seconds=tick()-begin,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
