"""Spend the same 2,728 bytes on exchanging, amplifying or offsetting feedback."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import perf_counter as tick
import math
import struct
import sys

import torch as t
from mask import check, runtime, emit, sha, attach, rows, Resident
from common import raw
from mediation import TRACE
from smallfit import check_inputs, digest, SEEDS, ordered, ceiling

KINDS=('exchange','diagonal','offset')


def decode(blob,kind):
    head=struct.pack('<4sBBH',b'FB15',KINDS.index(kind),24,2304)
    check(len(blob)==2728 and blob[:8]==head and sha256(blob[:-32]).digest()==blob[-32:],'packet')
    a=t.frombuffer(bytearray(blob[8:2312]),dtype=t.int8).float()
    b=t.frombuffer(bytearray(blob[2312:-32]),dtype=t.float32).view(24,4)
    check(bool((a.abs()<=127).all() and (b.abs()<=1).all()),'domain')
    return a/32,b


def change(x,kind,s):
    if kind=='offset':
        return tuple(a+b for a,b in zip(x,s,strict=True))
    if kind=='diagonal':
        return tuple(a+a*b for a,b in zip(x,s,strict=True))
    check(kind=='exchange','mode')
    q,k,v,m=x
    a,b,c,d=s
    q=q+a*m
    k=k+b*v
    v=v+c*k
    m=m+d*q
    return q,k,v,m


@contextmanager
def bind(run,kind,params):
    s=run.serve
    before=s.normal,s.faster
    check(s.public is None and not hasattr(run.model,'history'),'busy')
    direction,gains=params
    record=dict(calls=0,changed_rows=0)
    def subclass(cls):
        def block(model,i,h,states,msg):
            slot=record['calls']%48
            check(TRACE[slot]==i and (msg is not None)==(18<=slot<42),'visit')
            record['calls']+=1
            if msg is not None:
                record['changed_rows']+=len(h)
                msg=change(msg,kind,gains[slot-18,:,None]*direction)
            return cls.block(model,i,h,states,msg)
        return type('Feedback',(cls,),dict(block=block))
    try:
        s.normal,s.faster=map(subclass,before)
        yield record
        check(record['calls']%48==0 and record['changed_rows']>0,'incomplete')
    finally:
        s.normal,s.faster=before
        check(not hasattr(run.model,'history'),'cache')


class Fit:
    def __init__(self,kind,seed):
        self.kind=kind
        gen=t.Generator().manual_seed(seed)
        self.x=(t.randn(2304,generator=gen)*32).round().clamp(-127,127).requires_grad_()
        self.y=t.zeros((24,4),requires_grad=True)
        self.opt=t.optim.Adam([dict(params=[self.x],lr=1.92),dict(params=[self.y],lr=.05)],
                              eps=1.e-9,foreach=False)

    @t.no_grad()
    def encode(self):
        data=struct.pack('<4sBBH',b'FB15',KINDS.index(self.kind),24,2304)
        data+=bytes(raw(self.x.round().to(t.int8)))+bytes(raw(self.y))
        return data+sha256(data).digest()

    @t.enable_grad()
    def active(self,blob,train=True):
        a,b=decode(blob,self.kind)
        if train:
            a=a+(self.x-self.x.detach())/32
            b=b+(self.y-self.y.detach())
        return a,b

    @t.no_grad()
    def update(self):
        norms=[float(v.grad.norm()) for v in (self.x,self.y)]
        check(norms[-1]>0,'dead')
        norm=t.nn.utils.clip_grad_norm_([self.x,self.y],1.,error_if_nonfinite=True)
        self.opt.step()
        self.x.clamp_(-127,127)
        self.y.clamp_(-1,1)
        return dict(gradient=float(norm),parts=norms,peak=float(self.y.abs().max()))


def batch(run,arm,fit,data,step,update,root):
    import backprop as bp
    import target_loss as cost
    from run import model
    model.guard(32)
    begin=tick()
    fit.opt.zero_grad(set_to_none=True)
    tree,y,n=cost.trace(data)
    packet=fit.encode()
    audit=None
    stats={}
    s=run.serve
    with t.set_grad_enabled(update),bind(run,fit.kind,fit.active(packet,update)):
        s.set([],False)
        try:
            h=bp.features(run.model,tree)
            if step==1:audit=cost.compare(run.model,h,y)
            loss,hits,adj=cost.pass_vjp(h,run.model.d['lm_head.weight'],y)
            if update:
                t.autograd.backward(h,adj)
                stats=fit.update()
        finally:
            s.clear()
    check(digest(run.weights)==root and math.isfinite(float(loss)),'drift')
    emit(event='update' if update else 'validation',arm=arm,step=step,tokens=n,
         packet=sha(packet),loss=float(loss),hits=hits,seconds=tick()-begin,original=root,
         adjoint_check=audit,peak_kib=ceiling(),**stats)
    return float(loss),step,packet


def main(out,replica=None):
    begin=tick()
    names=[a+'1' for a in KINDS] if replica is None else [KINDS[KINDS.index(replica)]+x for x in '23']
    runtime('st15_exchange','train,validation,dev-prompts,retain')
    emit(event='study',arms=names,inputs=check_inputs())
    tok=attach()
    train,val,dev=(rows(tok,s) for s in ('train','validation','dev'))
    check((len(train),len(val),len(dev))==(16,4,16),'sets')
    run=Resident(tok)
    root=digest(run.weights)
    for arm in names:
        start=tick()
        kind,seed=arm[:-1],SEEDS[int(arm[-1])-1]
        fit=Fit(kind,seed)
        init=fit.encode()
        with bind(run,kind,decode(init,kind)):
            check(t.equal(run.probe(),run.ref),'zero intervention')
        emit(event='initialize',arm=arm,seed=seed,initial=sha(init),neutral=True)
        trials=[]
        for epoch in (1,2):
            for j,b in enumerate(ordered(train,epoch,seed),1):
                batch(run,arm,fit,b,8*(epoch-1)+j,True,root)
            trials.append(batch(run,arm,fit,val,8*epoch,False,root))
        loss,step,packet=min(trials)
        path=out/(arm+'.bin')
        with path.open('xb') as f:f.write(packet)
        pick=path.read_bytes()
        check(pick==packet,'saved')
        emit(event='selected',arm=arm,loss=loss,step=step,packet=sha(pick))
        mark=tick()
        with bind(run,kind,decode(pick,kind)) as record:
            install=tick()-mark
            emit(event='active',arm=arm,packet=sha(pick),install=install,**run.facts())
            run.decode(dev,arm,out)
            end=tick()
        undo=tick()-end
        run.verify(arm,full=True)
        emit(event='closed',arm=arm,undo=undo,verify=tick()-end-undo,seconds=tick()-start,
             peak_kib=ceiling(),**record)
        check(tick()-begin<75*60,'deadline')
    emit(event='complete',seconds=tick()-begin,count=len(names),peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),*sys.argv[2:])
