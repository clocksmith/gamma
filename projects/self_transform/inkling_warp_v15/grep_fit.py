"""Fit the standard rank-one Grep control from eighteen public support requests only."""
from pathlib import Path
from time import perf_counter as now
import sys

from mask import check,sha,emit,runtime,attach,Resident
from desks import key
from programs import Fit,bind,unpack
from smallfit import digest,run_batch,ceiling
from grep_input import create

PIN='c2abc04ed344c710f1b92bf5c28f1d7d663609d644cf334325ec3492c7983875'


def batches(items):
    for e in range(3):
        order=sorted(items,key=lambda row:key(['grep',e,row['case']]))
        for j in range(0,18,3):yield order[j:j+3]


def main(out):
    runtime('st15_grep_fit','scope.inputs:18,retain')
    start=now()
    s=Resident(attach())
    source=create(s.tok,Path(__file__).resolve().parent/'scope.inputs')
    check(key(source)==PIN and len(source['history'])==3047,'program source')
    model=Fit(s,'attention',151959)
    root=digest(s.weights)
    order=list(batches(source['support']))
    emit(event='support',source=PIN,seed=151959,order=key(order),root=root)
    for j,rows in enumerate(order,1):
        check(all(len(r['goal'])==2 for r in rows),'label')
        run_batch(s,model,rows,'grep',j,True,root)
        check(now()-start<25*60,'duration')
    blob=model.blob()
    path=out/'grep.bin'
    with path.open('xb') as f:f.write(blob)
    check(path.read_bytes()==blob and len(blob)==12360,'disk')
    trained=now()
    s.verify('training',full=True)
    with bind(s,'attention',unpack('attention',blob,3)):
        emit(event='active',packet=sha(blob),**s.facts())
    s.verify('release',full=True)
    emit(event='complete',train_s=trained-start,seconds=now()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
