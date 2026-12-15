"""End-to-end task gradients for a single 96-site, shared, bounded packet."""
from contextlib import contextmanager
import gc
import json
import math
from pathlib import Path
import resource
import sys
from time import perf_counter as now

import torch as t

from basis import MODE, apply_vera, initial, exact_codes, params, vera_matrices
from common import HERE, NAMES, base, check, emit, runtime, sha
from integrity import digest
from live import Resident, attach, preflight, rows
from packet import Engine, RAW, WAVE, VERA, Q2, REAL, Refusal, compress, decode, encode, unpack_codes

ARMS = ('wave','q2','real','rank1','vera')
Q38 = 1<<38


def rms(x):
    return float(x.double().square().mean().sqrt())


class Shared:
    def __init__(self, name, blob, weights):
        self.name = name
        self.mode = MODE.get(name,WAVE)
        packet = decode(blob)
        check(packet.alignment==RAW and self.mode==packet.mode,'mode')
        self.fields = []
        self.weights = weights
        self.inputs = []
        units, starts, groups = [],[],[]
        self.bases = {}
        # Retain the original signed codes as latent variables. Their RMS sets the step unit.
        for family in range(4):
            if family==3:
                payload=[compress(x,self.mode==Q2)[0] for x in initial(family,name)]
            else:
                payload=packet.factors[family]
            def as_float(b):
                if self.mode==Q2:
                    return unpack_codes(b)
                return t.frombuffer(bytearray(b),dtype=t.int8).float()
            pair=tuple(as_float(b).requires_grad_() for b in payload)
            self.inputs.append(pair)
            for x in pair:
                groups.append(dict(params=[x],lr=.06*rms(x.detach())))
        norm = {'q2':2.,'wave':.71}.get(name,1.)
        for i,w in enumerate(weights):
            factor,shift,sigma,stride=packet.sites[i]
            if i%4==3:
                check(factor==0,'router was active')
                st=float(w.std())
                sigma=round(st*(1<<23))
                shift=base.pick_lut_shift_q23(st)[0]
            check(stride==1,'stride')
            self.fields.append((shift,sigma,stride))
            r,g=self.inputs[i%4]
            unit=.01*(sigma/(1<<23))/(norm*rms(r.detach())*rms(g.detach()))
            units.append(unit)
            starts.append((factor/Q38)/unit)
            if self.mode==VERA:
                self.bases[i]=vera_matrices(i)
        self.unit=t.tensor(units,dtype=t.float64)
        self.beta=t.tensor(starts,dtype=t.float64,requires_grad=True)
        self.variables=[v for p in self.inputs for v in p]+[self.beta]
        groups.append(dict(params=[self.beta],lr=.12))
        self.optimizer=t.optim.Adam(groups,eps=1e-9,foreach=False)
        p=decode(self.blob())
        check(p.factors[:3]==packet.factors[:3] and
              all(p.sites[i]==packet.sites[i] for i in range(96) if i%4!=3),'anchor codes changed')
        check(all(p.sites[i][0]==0 for i in range(3,96,4)), 'router start')

    def blob(self):
        gains=(self.beta.detach()*self.unit).tolist()
        return encode(self.mode,RAW,self.inputs,[(a,*f) for a,f in zip(gains,self.fields,strict=True)])

    @t.enable_grad()
    def propagate(self,grads):
        """Contract against one site at a time. The resident base is already restored."""
        check(len(grads)==96 and self.mode!=VERA,'gradient coverage')
        for i,(g,w) in enumerate(zip(grads,self.weights,strict=True)):
            check(t.isfinite(g).all(),'nonfinite network derivative')
            x,y=params(*self.inputs[i%4],self.name)
            gain=self.unit[i]*self.beta[i]
            if self.name in ('rank1','q2'):
                z=((x@g)*y).sum()*gain
            else:
                shift,sigma,_=self.fields[i]
                def phi(v):
                    if self.mode==REAL:
                        return (v*((1<<23)/sigma)).clamp(-4.,4.)
                    return (v*(2*math.pi*(1<<23)/(1<<(shift+10)))).sin()
                a,b=w[:,::2],w[:,1::2]
                row=gain*x[:,None]
                du=row*y[None,::2]*phi(b)
                dv=row*y[None,1::2]*phi(a+du)
                z=(du*g[:,::2]).sum()+(dv*g[:,1::2]).sum()
            z.backward()

    def step(self):
        check(all(x.grad is not None and t.isfinite(x.grad).all() for x in self.variables),'factor derivative')
        groups=[float(x.grad.norm()) for x in self.variables]
        norm=t.nn.utils.clip_grad_norm_(self.variables,1.,error_if_nonfinite=True)
        self.optimizer.step()
        with t.no_grad():
            self.beta.clamp_(-4,4)
        return dict(gradient=float(norm),parts=groups,max_gain=float(self.beta.detach().abs().max()))

    @contextmanager
    def vera(self,session,blob,training):
        """Use exactly the signed vectors from disk, including on training forwards."""
        p=decode(blob)
        at=session.model.attention
        check(self.mode==p.mode==VERA and 'read' not in vars(at),'VeRA binding')
        original=at.read
        router = NAMES[3]
        coeff={}
        started=now()
        extra=sum(v.nbytes for pair in self.bases.values() for v in pair)
        gates={}
        with t.set_grad_enabled(training):
            for i,w in enumerate(self.weights):
                r,g,s=exact_codes(p,i,w)
                if training:
                    a,b=self.inputs[i%4]
                    sr,sg=compress(a)[1],compress(b)[1]
                    r=r+(a-a.detach())/sr
                    g=g+(b-b.detach())/sg
                    s=s+(self.beta[i]-self.beta[i].detach())*(self.unit[i]*sr*sg)
                coeff[i]=(r,g,s,self.bases[i])
                extra+=r.nbytes+g.nbytes
                if i%4==3:
                    left,right=self.bases[i]
                    gates[i//4]=w+((left*r[:,None])@(right*g[:,None]))*s
                    check(t.isfinite(gates[i//4]).all(),'invalid gate')
                    extra+=w.nbytes
        def read(x,i,key):
            v=original(x,i,key)
            if key in NAMES[:3]:
                v=v+apply_vera(x,*coeff[i*4+NAMES.index(key)])
            return v
        layers=session.model.layers
        check(all(layers[j][router] is self.weights[4*j+3] for j in gates),'router identity')
        costs=[]
        try:
            for j,matrix in gates.items():
                layers[j][router]=matrix
            at.read=read
            costs.append(dict(sign=1,ms=1000*(now()-started),extra=extra))
            yield costs
        finally:
            started=now()
            if 'read' in vars(at):
                del at.read
            for j in gates:
                layers[j][router]=self.weights[4*j+3]
            costs.append(dict(sign=-1,ms=1000*(now()-started)))

    def install(self,session,engine,blob,training=False):
        if self.mode==VERA:
            return self.vera(session,blob,training)
        return engine.installed(blob)


def update(session,engine,fit,batch,step,root):
    import backprop as bp
    import target_loss as cost
    from run import model
    model.guard(32)
    start=now()
    tree,y,n=cost.trace(batch)
    m=session.model
    weights=fit.weights
    fit.optimizer.zero_grad(set_to_none=True)
    blob=fit.blob()
    live=fit.mode==VERA
    grads=None
    with fit.install(session,engine,blob,True):
        if not live:
            check(all(w.grad is None and not w.requires_grad for w in weights),'stale leaf')
        try:
            if not live:
                for w in weights:
                    w.requires_grad_(True)
            with t.enable_grad():
                h=bp.features(m,tree)
            ref=cost.compare(m,h,y) if step==1 else None
            loss,hits,adj=cost.pass_vjp(h,m.d['lm_head.weight'],y)
            if live:
                t.autograd.backward(h,adj)
            else:
                grads=t.autograd.grad(h,weights,grad_outputs=adj)
            del h
        finally:
            if not live:
                for w in weights:
                    w.requires_grad_(False)
    check(digest(weights)==root,'training drift')
    if not live:
        fit.propagate(grads)
        del grads
    info=fit.step()
    emit(event='update',arm=fit.name,step=step,loss=float(loss),hits=int(hits),count=n,
         adjoint_check=ref,used=sha(blob),original=root,seconds=now()-start,
         peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**info)


def validation(session,engine,fit,batch,step,root):
    import backprop as bp
    import target_loss as cost
    blob=fit.blob()
    tree,y,n=cost.trace(batch)
    with fit.install(session,engine,blob):
        h=bp.features(session.model,tree)
        loss,hits,_=cost.pass_vjp(h,session.model.d['lm_head.weight'],y)
    check(digest(fit.weights)==root and math.isfinite(float(loss)),'validation')
    emit(event='validation',arm=fit.name,step=step,loss=float(loss),hits=int(hits),
         count=n,packet=sha(blob),original=root)
    return float(loss),step,blob


def train(session,engine,fit,out,root):
    import target_loss as cost
    train_rows=rows(session.tok,'train')
    val=rows(session.tok,'validation')
    check(len(train_rows)==16 and len(val)==4,'inputs')
    saved=[]
    i=0
    for epoch in (1,2):
        for batch in cost.order(train_rows,epoch,width=2):
            i+=1
            update(session,engine,fit,batch,i,root)
        saved.append(validation(session,engine,fit,val,i,root))
    check(i==16,'steps')
    loss,step,best=min(saved)
    path=out/(fit.name+'.bin')
    with path.open('xb') as f:
        f.write(best)
    check(path.read_bytes()==best,'packet replay')
    packet=decode(best)
    emit(event='selected',arm=fit.name,step=step,loss=loss,packet=sha(best),bytes=len(best),
         zero_gain=[i for i,z in enumerate(packet.sites) if z[0]==0])
    return best


def evaluate(session,engine,fit,out,blob,root):
    with fit.install(session,engine,blob) as timing:
        emit(event='active',arm=fit.name,packet=sha(blob),install=timing[0],**session.facts())
        session.decode(rows(session.tok,'dev'),fit.name,out)
    check(digest(fit.weights)==root,'evaluation drift')
    session.verify(fit.name,full=True)
    emit(event='closed',arm=fit.name,undo=timing[1],original=root)


def main(packets,out,library,names):
    runtime('st14_direct','TASKS.sha256')
    tok=attach()
    preflight(tok)
    names=names or list(ARMS)
    check(set(names)<=set(ARMS) and len(set(names))==len(names),'unexpected arms')
    fits=[json.loads(s) for s in (HERE/'receipts/fits.jsonl').read_text().splitlines()]
    expected={r['arm']:r['digest'] for r in fits if r.get('event')=='packet'}
    session=Resident(tok)
    root=digest(session.weights)
    engine=Engine(library,session.weights)
    emit(event='kernel',sha=sha(library.read_bytes()),original=root,arms=names)
    for name in names:
        blob=(packets/(name+'.bin')).read_bytes()
        check(sha(blob)==expected[name],'wrong activation fit')
        emit(event='start',arm=name,parent=sha(blob))
        fit=Shared(name,blob,session.weights)
        try:
            selected=train(session,engine,fit,out,root)
            evaluate(session,engine,fit,out,selected,root)
        except Refusal as e:
            check(digest(fit.weights)==root,'refusal mutated state')
            session.verify(name,full=True)
            emit(event='rejected',arm=name,reason=str(e))
        del fit
        gc.collect()
    emit(event='complete',arms=names,original=root)


if __name__=='__main__':
    main(*(Path(q).resolve() for q in sys.argv[1:4]),sys.argv[4:])
