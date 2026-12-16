"""Fit a score shear using the same unmodified terminal states as the rank-three trial."""
from pathlib import Path
from time import perf_counter as now
import math
import sys
import torch as t

from mask import check,emit,attach,Resident,runtime,sha
from common import raw
from desk_serve import load,INPUTS
from desks import key
from calls import orders
from call_head import bucket,objective
from call_language import Language,trace
from tape import precompute
from shear import READ,WRITE,FLAGS,MODES,inventory,anchors,features,evidence,mapping,width,pack,unpack
from smallfit import ceiling

PENALTIES=(2.,.5,.125,.03125)


def collect(s,tasks,lang,start):
    head=s.model.d['lm_head.weight']
    labels={q['case']:d for d,data in tasks.items() for q in data['fit']+data['val']['catalog']}
    results=[]
    w=t.tensor(inventory(lang)[1])
    batches=orders(tasks)
    emit(event='input',input=INPUTS,order=key(list(batches)),schema=sha(lang.schema),
         read=READ,write=WRITE,channels=key(inventory(lang)),modes=MODES,penalties=PENALTIES)
    for split,groups in zip(('train','validation'),batches,strict=True):
        parts=[]
        for j,group in enumerate(groups):
            begin=now()
            d,={labels[q['case']] for q in group}
            history,target=precompute(s,group)
            h=history[:,0].contiguous()
            entries=bucket(lang,d,group,h,target)
            if not j:objective(entries,None,head,1,s.model.logits)
            states,context,ids,y,copied=entries
            length=[len(r['goal'])for r in group]
            roots=h[t.tensor(length).cumsum(0)-t.tensor(length)]
            sizes=t.tensor([sum(len(x)>1 for _,x,_ in trace(lang,d,r))for r in group])
            check(sizes.sum()==len(states) and (sizes>0).all(),'requests')
            initial=roots.repeat_interleave(sizes,dim=0)
            original=(head[ids.clamp_min(0)].float()*states[:,None]).sum(-1)
            place=mapping(ids,w,context)
            parts.append((states,initial,context,original,place,ids>=0,y,copied,sizes))
            emit(event='captured',index=j,split=split,desk=d,positions=len(h),decisions=len(y),copy=int(copied.sum()),
                 features=sha(raw(h)),target=sha(raw(target)),initial=sha(raw(initial)),
                 seconds=now()-begin,peak_kib=ceiling())
            check(now()-start<4200,'capture budget')
        allrows=[]
        for k,cells in enumerate(zip(*parts,strict=True)):
            if k in (3,4,5):
                cells=[t.nn.functional.pad(x,(0,max(z.shape[1]for z in cells)-x.shape[1]),
                                           value=WRITE if k==4 else 0) for x in cells]
            allrows.append(t.cat(cells,0))
        results.append(allrows)
    return results


def logits(batch,x,m):
    _,_,_,original,place,legal,*_=batch
    added=t.nn.functional.pad(x@m.T,(0,1))
    raw=original+added.gather(1,place)
    return (30*(raw/30).tanh()).masked_fill(~legal,-t.inf)


def evaluate(batch,x,m):
    gold,copy,sizes=batch[-3:]
    scores=logits(batch,x,m)
    passed=(scores.argmax(1)==gold)
    hits=[int(v.all())for v in passed.split(sizes.tolist())]
    return dict(n=len(gold),hits=int(passed.sum()),copy=int(passed[copy].sum()),
                loss=t.nn.functional.cross_entropy(scores,gold).item(),greedy=sum(hits),
                bits=''.join(map(str,hits)))


def train(data,x,penalty):
    m=t.zeros(WRITE,x.shape[1],requires_grad=True)
    solver=t.optim.LBFGS([m],max_iter=70,history_size=14,line_search_fn='strong_wolfe')
    def closure():
        solver.zero_grad(set_to_none=True)
        ce=t.nn.functional.cross_entropy(logits(data,x,m),data[6],reduction='sum')
        value=ce+(.5*penalty)*m.square().sum()
        check(t.isfinite(value).item(),'objective')
        value.backward()
        return value
    with t.enable_grad():solver.step(closure)
    return m.detach(),solver.state[m]['n_iter']


def as_rows(batch,read,w,mode,m,stats,head):
    """Check equality with a real-valued change to 64 head rows plus offsets."""
    h,h0,state,orig,idx,allowed,*_=batch
    x=evidence(mode,read,h,h0)
    full=features(x,state,*stats)@m.T
    weight=head[w].float()
    # Put the dependence on current h into the vocabulary matrix.
    width=read.size(0)
    frozen=x.clone()
    frozen[:,:width]=0
    offsets=features(frozen,state,*stats)@m.T
    delta=(m[:,:width]/(math.sqrt(READ)*stats[1][:width]))@read
    direct=h@weight.T+full
    composed=h@(weight+delta).T+offsets
    error=float((direct-composed).abs().max())
    check(error<.005,'materialized rows')
    # For literals the policy writes only separators. Never change the score of a copied word.
    active=(idx<WRITE)&allowed
    raw_delta=(direct-h@weight.T).gather(1,idx.clamp_max(WRITE-1))
    out=30*((orig+t.where(active,raw_delta,0.))/30).tanh()
    check(float((out-logits(batch,features(x,state,*stats),m))[allowed].abs().max())<.001,'sparse projection')
    return error,int(t.linalg.matrix_rank(delta.double()))


def fit(mode,lang,head,data,out):
    start=now()
    read,w=anchors(lang,mode,head)
    rawx=[evidence(mode,read,b[0],b[1]) for b in data]
    z=rawx[0]
    stats=(z.mean(0).half().float(),z.std(0,correction=0).clamp_min(.01).half().float()) if z.numel() else (
        t.empty(0),t.empty(0))
    xs=[features(x,b[2],*stats)for x,b in zip(rawx,data,strict=True)]
    check(xs[0].shape==(1277,width(mode)+FLAGS),'features')
    proposals=[]
    for penalty in PENALTIES:
        weights,steps=train(data[0],xs[0],penalty)
        packet=pack(lang.schema,mode,stats,weights)
        actual,m=unpack(lang.schema,mode,packet)
        check(all(t.equal(a,b) for a,b in zip(stats,actual)),'scales')
        val=evaluate(data[1],xs[1],m)
        emit(event='trial',mode=mode,penalty=penalty,steps=steps,val=val,packet=sha(packet))
        proposals.append((val['loss'],-penalty,packet))
    _,minus,packet=min(proposals)
    path=out/(mode+'.bin')
    with path.open('xb')as f:f.write(packet)
    actual,m=unpack(lang.schema,mode,path.read_bytes())
    check(path.read_bytes()==packet,'write')
    error,rank=as_rows(data[1],read,w,mode,m,actual,head)
    emit(event='selected',mode=mode,penalty=-minus,packet=sha(packet),size=len(packet),
         train=evaluate(data[0],xs[0],m),val=evaluate(data[1],xs[1],m),error=error,rank=rank,
         basis=sha(raw(read))if read.numel() else None,seconds=now()-start,peak_kib=ceiling())


def process(source,out):
    runtime('st15_shear','desks.json:fit,val-catalog + retain')
    start=now()
    tasks=load(source)
    resident=Resident(attach())
    lang=Language(resident.tok,tasks)
    trainset,validation=data=collect(resident,tasks,lang,start)
    check(len(trainset[0])==1277 and len(validation[0])==422,'splits')
    resident.verify('capture',full=True)
    def base(b):return evaluate(b,t.zeros(len(b[0]),1),t.zeros(WRITE,1))
    emit(event='reference',train=base(trainset),val=base(validation),bytes=sum(x.nbytes for z in data for x in z))
    for mode in MODES:
        fit(mode,lang,resident.model.d['lm_head.weight'],data,out)
        check(now()-start<4800,'time')
    resident.verify('selection',full=True)
    emit(event='complete',seconds=now()-start,peak_kib=ceiling())


if __name__=='__main__':
    process(*map(Path,sys.argv[1:]))
