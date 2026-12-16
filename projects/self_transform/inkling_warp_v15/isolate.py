"""Compare learned, initial and transferred factors at a single family of sites."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as now
import resource
import sys
import torch as t
from mask import attach, check, runtime, emit, rows, Resident, sha, HERE
from common import NAMES,raw
from programs import bind,unpack
from mediation import TRACE
from tiny import encode,decode

FS=('raw','seed','move','swap','roll','bias','sign','direction')
SHORT=('sign','direction')
REF=HERE/'receipts'


def read_fit(j):
    start=(REF/f'start{j}.bin').read_bytes()
    final=(REF/f'breadth01_attention{j}.bin').read_bytes()
    return unpack(start,'attention',3),unpack(final,'attention',3)


def variants():
    before,q=read_fit(1)
    r,g,_=q[0,2]
    u,v,_=before[0,2]
    s,w=read_fit(2)
    other=w[0,2][1]-s[0,2][1]
    d=g-v
    sign=lambda x:2*(x>=0).float()-1
    return q,dict(raw=(r,g),seed=(r,v),move=(r,d),swap=(r,other),roll=(r,d.roll(1151)),
                  bias=(r,None),sign=(sign(r),sign(g)),direction=(sign(r-u),sign(d)))


def train_features(run,program):
    import target_loss as cost
    import backprop as bp
    examples=rows(run.tok,'train')
    at=run.model.attention
    result=[[] for _ in range(24)]
    with bind(run,'attention',program):
        previous=at.read
        def tap(x,i,name):
            if name==NAMES[2]:
                result[i].append(x.clone())
            return previous(x,i,name)
        at.read=tap
        for j in range(0,16,4):
            tree,_,_=cost.trace(examples[j:j+4])
            run.serve.set([],False)
            try:
                bp.features(run.model,tree)
            finally:
                run.serve.clear()
        at.read=previous
    for i,xs in enumerate(result):
        check(len(xs)==4*TRACE.count(i),'captures')
    return [t.cat(xs,dim=0) for xs in result]


def calibrate(q,features,write,read):
    """Best scalar for each fixed rank-one direction on the training activations."""
    r,g,_=q[0,2]
    r,g,write=r.double(),g.double(),write.double()
    a,c=[],[]
    for i,x in enumerate(features):
        xx=x.double()
        u=xx@g
        v=t.ones_like(u) if read is None else xx@read.double()
        xy=t.dot(r,write)*t.dot(u,v)
        yy=t.dot(write,write)*t.dot(v,v)
        zz=t.dot(r,r)*t.dot(u,u)
        check(min(yy,zz)>0,'empty readout')
        a.append(float(q[i,2][2]*float(xy/yy)))
        c.append(float(xy.square()/yy/zz))
    return a,c


@contextmanager
def value(run,params):
    w,r,gains=params
    at=run.model.attention
    original=at.read
    check('read' not in vars(at),'busy')
    counters={'calls':0,'rows':0}
    def overlay(x,i,key):
        y=original(x,i,key)
        if key!=NAMES[2]:return y
        check(i==TRACE[counters['calls']%48],'ordinal')
        counters['calls']+=1
        counters['rows']+=len(x)
        u=t.ones(len(x)) if r is None else x@r
        return y+u[:,None]*(gains[i]*w)
    try:
        at.read=overlay
        yield counters
        check(counters['calls']>0 and counters['calls']%48==0,'visits')
    finally:
        del at.read


def main(out):
    start=now()
    runtime('st15_isolate','train,dev-prompts,retain')
    tok=attach()
    q,pairs=variants()
    run=Resident(tok)
    with bind(run,'attention',q):
        check(run.facts()['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44','first fit')
    x=train_features(run,q)
    emit(event='features',count=[len(z) for z in x],hashes=[sha(raw(z)) for z in x],
         bytes=sum(z.nbytes for z in x),seconds=now()-start)
    programs={}
    for arm,(w,r) in pairs.items():
        gains,frac=calibrate(q,x,w,r)
        if arm=='raw':
            check(min(frac)>.9999999,'identity')
            gains=[float(q[i,2][2]) for i in range(24)]
        blob=b''
        if arm in SHORT:
            blob=encode(w.tolist(),r.tolist(),gains)
            file=out/(arm+'.bin')
            with file.open('xb') as f:f.write(blob)
            w,r,gains=map(t.tensor,decode(file.read_bytes()))
            w,r=w.float(),r.float()
        programs[arm]=(w,r,t.as_tensor(gains,dtype=t.float32))
        emit(event='fit',arm=arm,projection=frac,sha_packet=sha(blob),packet=len(blob),
             coefficient=sha(raw(programs[arm][-1])))
    del x
    run.verify('calibration',full=True)
    for arm in FS:
        check(now()-start<45*60,'clock')
        t0=now()
        with value(run,programs[arm]) as counters:
            active=run.facts()
            emit(event='active',arm=arm,**active)
            run.decode(rows(tok,'dev'),arm,out)
        run.verify(arm,full=True)
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        check(peak<52*2**20,'rss')
        emit(event='closed',arm=arm,seconds=now()-t0,peak_kib=peak,**counters)
    check(now()-start<45*60,'duration')
    emit(event='complete',count=len(FS),seconds=now()-start)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
