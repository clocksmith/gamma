"""Fit one compact specialist across the six open assistant domains."""
from pathlib import Path
import random
import sys
from time import perf_counter as now
import torch as t

from desk_serve import INPUTS,load,predict
from desks import DESKS,key
from smallfit import digest,run_batch,ceiling
from mask import attach,Resident,emit,runtime,check,sha
from programs import Fit,unpack,bind

SEED=151935
LIMIT=105*60


def orders(tasks):
    train=[]
    valid=[]
    # Spread all actions across both halves. Keep one catalog within a training batch.
    for phase in (0,1):
        batches=[]
        for desk in DESKS:
            z=tasks[desk]
            x=z['fit']
            keep=[r for j,r in enumerate(x) if j%6//3==phase]
            random.Random(str(SEED)+desk+str(phase)).shuffle(keep)
            batches.extend(keep[i:i+3] for i in range(0,len(keep),3))
            if not phase:
                v=z['val']['catalog']
                valid.extend(v[i:i+4] for i in range(0,len(v),4))
        random.Random(SEED+phase).shuffle(batches)
        train.extend(batches)
    sets=[]
    for buckets,n in ((train,192),(valid,64)):
        unique={r['case'] for rows in buckets for r in rows}
        check(len(unique)==n==sum(map(len,buckets)),'distinct')
        for rows in buckets:
            check(sum(len(r['ids'])+len(r['goal'])-1 for r in rows)<=900,'tokens')
        sets.append(unique)
    dev={r['case'] for d in DESKS for r in tasks[d]['dev']['catalog']}
    check(len(train)==64 and len(valid)==18 and len(dev)==128 and len(dev.union(*sets))==384,'population')
    return train,valid


def fit_all(s,train,val,start):
    root=digest(s.weights)
    model=Fit(s,'attention',SEED)
    initial=model.blob()
    with bind(s,'attention',unpack(initial,'attention',3)):
        check(t.equal(s.probe(),s.ref),'neutral')
    emit(event='initial',seed=SEED,initial=sha(initial),site_digest=root,bytes=len(initial))
    trials=[]
    for step,b in enumerate(train,1):
        run_batch(s,model,b,'shared',step,True,root)
        check(now()-start<LIMIT,'time')
        if step not in (32,64):continue
        sums=n=0
        blob=model.blob()
        for rows in val:
            loss,_,p=run_batch(s,model,rows,'shared',step,False,root)
            check(p==blob,'unfrozen')
            words=sum(len(r['goal']) for r in rows)
            sums+=loss*words
            n+=words
            check(now()-start<LIMIT,'time')
        emit(event='candidate',step=step,packet=sha(blob),tokens=n,loss=sums/n)
        trials.append((sums/n,step,blob))
    return min(trials)


def run(source,out):
    runtime('st15_assistant','desks.json:fit,val-catalog,dev-catalog,retain')
    start=now()
    tasks=load(source)
    train,val=orders(tasks)
    emit(event='study',input=INPUTS,order=key([train,val]),desks=list(DESKS))
    s=Resident(attach())
    begin=now()
    loss,step,program=fit_all(s,train,val,start)
    packet=out/'shared.bin'
    with packet.open('xb') as f:f.write(program)
    stored=packet.read_bytes()
    check(program==stored and len(program)==12360,'stored')
    emit(event='selected',step=step,loss=loss,packet=sha(stored),seconds=now()-begin,peak_kib=ceiling())
    s.verify('training',full=True)
    for d in DESKS:
        arm=d+'_shared'
        begin=now()
        values=unpack(packet.read_bytes(),'attention',3)
        active=sum({v.data_ptr():v.nbytes for row in values.values() for v in row}.values())
        with bind(s,'attention',values):
            emit(event='attached',arm=arm,packet=sha(stored),bytes=active,seconds=now()-begin)
            emit(event='active',arm=arm,**s.facts())
            predict(s,tasks[d]['dev']['catalog'],arm,out)
            done=now()
        del values
        clear=now()
        s.verify(arm,full=True)
        emit(event='closed',arm=arm,undo_s=clear-done,verify_s=now()-clear,peak_kib=ceiling())
        check(now()-start<LIMIT,'time')
    emit(event='complete',seconds=now()-start,peak_kib=ceiling())


if __name__=='__main__':
    run(*[Path(x).resolve() for x in sys.argv[1:]])
