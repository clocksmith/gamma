"""Steer a later attention write from the same layer's earlier scalar observation."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as tick
import math
import sys
import torch as t
from mask import check,emit,runtime,sha,rows,attach,Resident
from mediation import TRACE
from smallfit import ordered,digest,SEEDS,check_inputs,ceiling
from carry_code import MODES,encode,sizes,parse

SITE='self_attn.o_proj.linear.weight'


def decode(mode,p):
    return tuple(t.tensor(x,dtype=t.float32) for x in parse(mode,p))


class Fit:
    def __init__(self,mode,seed):
        self.mode=mode
        random=t.Generator().manual_seed(seed)
        self.x=[(4*t.randn(n,generator=random)).round().clamp(-15,15).requires_grad_() for n in sizes(mode)]
        self.x.append(t.zeros(24,requires_grad=True))
        self.leaves=[q for q in self.x if q.numel()]
        self.opt=t.optim.Adam([dict(params=self.leaves[:-1],lr=.24),dict(params=[self.x[-1]],lr=.12)],
                              eps=1e-9,foreach=False)

    @t.no_grad()
    def packet(self):
        u,v,b=self.x
        return encode(self.mode,u.round().int().tolist(),v.round().int().tolist(),b.tolist())

    def active(self,blob,train=True):
        z=decode(self.mode,blob)
        if not train:return z
        return tuple(a+(b-b.detach()) for a,b in zip(z,self.x,strict=True))

    @t.no_grad()
    def update(self):
        norms=[float(x.grad.norm()) for x in self.leaves]
        check(norms[-1]>0,'no gradient')
        grad=t.nn.utils.clip_grad_norm_(self.leaves,1.,error_if_nonfinite=True)
        self.opt.step()
        for v in self.leaves[:-1]:v.clamp_(-15,15)
        self.x[-1].clamp_(-4,4)
        return dict(gradient=float(grad),parts=norms)


@contextmanager
def bind(run,mode,data):
    a=run.model.attention
    read=a.read
    check('read' not in vars(a) and not hasattr(run.model,'history') and run.serve.public is None,'busy')
    u,v,b=data
    u=u/4
    v=v/4
    retained={}
    stats=dict(calls=0,writes=0,peak_scalars=0)
    def visit(x,i,key):
        y=read(x,i,key)
        if key!=SITE:return y
        slot=stats['calls']%48
        check(TRACE[slot]==i and y.shape==(len(x),2304) and x.shape[1]==3072,'graph')
        stats['calls']+=1
        if not 6<=slot<42:return y
        if mode=='echo':
            old=retained.pop(i) if slot>=18 else None
            if slot<30:
                retained[i]=(y@v)/48
                stats['peak_scalars']=max(stats['peak_scalars'],len(retained)*len(y))
            if slot<18:return y
            check(old.shape==(len(y),),'length')
            amp=old
            if slot==41:check(not retained,'scratch')
        else:
            if slot<18:return y
            if mode=='head':amp=(x@v)/math.sqrt(3072)
            elif mode=='current':amp=(y@v)/48
            elif mode=='offset':amp=t.ones(len(y))
            else:raise ValueError('mode')
        stats['writes']+=1
        return y+(.01*b[slot-18]*amp[:,None])*u
    try:
        a.read=visit
        yield stats
        check(stats['calls']>0 and stats['calls']%48==0 and stats['calls']==2*stats['writes']
              and not retained,'incomplete')
    finally:
        del a.read
        retained.clear()
        check(not hasattr(run.model,'history'),'leaked history')


def batch(run,fit,b,root,name,step,train):
    import backprop as bp
    import target_loss as cost
    from run import model
    model.guard(32)
    start=tick()
    tree,goals,n=cost.trace(b)
    fit.opt.zero_grad(set_to_none=True)
    blob=fit.packet()
    stats={}
    audit=None
    with t.set_grad_enabled(train),bind(run,fit.mode,fit.active(blob,train)):
        run.serve.set([],False)
        try:
            h=bp.features(run.model,tree)
            if step==1:audit=cost.compare(run.model,h,goals)
            loss,hits,adj=cost.pass_vjp(h,run.model.d['lm_head.weight'],goals)
            if train:
                t.autograd.backward(h,adj)
                stats=fit.update()
        finally:run.serve.clear()
    check(digest(run.weights)==root and math.isfinite(float(loss)),'drift')
    emit(event='update' if train else 'validation',arm=name,step=step,loss=float(loss),hits=hits,tokens=n,
         original=root,packet=sha(blob),adjoint_check=audit,peak_kib=ceiling(),seconds=tick()-start,**stats)
    return float(loss),step,blob


def main(out,repeat=None):
    start=tick()
    names=([m+'1' for m in MODES] if repeat is None else [MODES[MODES.index(repeat)]+a for a in '23'])
    runtime('st15_carry','train,validation,dev-prompts,retain')
    emit(event='study',arms=names,inputs=check_inputs())
    tok=attach()
    train,val,dev=[rows(tok,k) for k in ('train','validation','dev')]
    check((len(train),len(val),len(dev))==(16,4,16),'splits')
    run=Resident(tok)
    root=digest(run.weights)
    for a in names:
        begun=tick()
        mode=a[:-1]
        seed=SEEDS[int(a[-1])-1]
        fit=Fit(mode,seed)
        zero=fit.packet()
        with bind(run,mode,decode(mode,zero)):
            check(t.equal(run.probe(),run.ref),'neutral')
        emit(event='initialize',arm=a,initial=sha(zero),neutral=True,seed=seed)
        trials=[]
        for epoch in (1,2):
            for j,b in enumerate(ordered(train,epoch,seed),1):
                batch(run,fit,b,root,a,(epoch-1)*8+j,True)
            trials.append(batch(run,fit,val,root,a,epoch*8,False))
        loss,step,blob=min(trials)
        f=out/(a+'.bin')
        with f.open('xb') as w:w.write(blob)
        check(f.read_bytes()==blob,'file')
        emit(event='selected',arm=a,step=step,loss=loss,packet=sha(blob))
        attach_at=tick()
        with bind(run,mode,decode(mode,f.read_bytes())) as stats:
            setup=tick()-attach_at
            emit(event='active',arm=a,install=setup,packet=sha(blob),bytes=len(blob),**run.facts())
            run.decode(dev,a,out)
            close=tick()
        undo=tick()-close
        run.verify(a,full=True)
        emit(event='closed',arm=a,undo=undo,verify=tick()-close-undo,peak_kib=ceiling(),seconds=tick()-begun,**stats)
        check(tick()-start<90*60,'budget')
    emit(event='complete',count=len(names),seconds=tick()-start,peak_kib=ceiling())


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),*sys.argv[2:])
