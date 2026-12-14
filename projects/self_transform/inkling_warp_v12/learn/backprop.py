"""One Inkling execution interface for true task VJPs, ordinary LoRA and in-place programs."""
from collections import Counter
import math, time
import torch as t
import program12 as cl
import peft_session as ps

SITES=(11,17,23)
TRACE=(11,17,11,17,11,17,23)
O='self_attn.o_proj.linear.weight'


class SiteCalls:
    def __init__(self,m):
        self.m=m
        self.layers={i:m.layers[i][O] for i in SITES}
        self.overlays=[]
        self.taps=None
        self.calls=[]

    def read(self,x,i,name):
        y=x@self.m.layers[i][name].T
        if name==O and i in SITES:
            self.calls.append(i)
            for factors in self.overlays:
                a,b=factors[i]
                y=y+(x@a.T)@b.T
            if self.taps is not None:
                y.retain_grad()
                self.taps.append((i,x.detach(),y))
        return y

    def verify(self):
        cl.require(tuple(self.calls)==TRACE,'projection calls')
        return dict(taps=self.calls.copy())


def bind(m,model,path):
    m.__class__=ps.install(model)
    m.attention=SiteCalls(m)
    m.active=[]
    matrix={}
    for i,w in m.attention.layers.items():
        cl.require(w is m.d[f'model.layers.{i}.'+O],'layer alias')
        x=w.detach().numpy()
        cl.require(w.data_ptr()==x.ctypes.data,'not installed in model')
        matrix[i]=x
    return cl.Runtime(matrix,path)


def features(m,tree,overlays=()):
    m.dist=tree.dist
    m.conv=tree.conv
    a=m.attention
    a.overlays=overlays
    a.calls.clear()
    try:
        h=m.hidden(tree.ids)[tree.ends]
        a.verify()
        return h
    finally:
        a.overlays=[]


def full_grad(m,tree,objective,verify=False):
    """A projection matrix has one leaf whether it is used one time or three."""
    group=m.attention
    if verify:group.taps=[]
    for v in group.layers.values():
        cl.require(not v.requires_grad and v.grad is None,'stale leaf')
        v.requires_grad_(True)
    try:
        with t.enable_grad():
            loss,readout=objective(features(m,tree))
            loss.backward()
        adj={k:w.grad for k,w in group.layers.items()}
        cl.require(all(v is not None and bool(t.isfinite(v).all()) for v in adj.values()),'model VJP')
        check=compare_taps(adj,group.taps) if verify else None
        return adj,float(loss.detach()),readout,check
    finally:
        for v in group.layers.values():
            v.requires_grad_(False)
            v.grad=None
        group.taps=None


@t.no_grad()
def compare_taps(grad,taps):
    cl.require(tuple(i for i,_,_ in taps)==TRACE,'tap schedule')
    report={}
    for i in SITES:
        vectors=[]
        total=t.zeros_like(grad[i])
        for j,k,y in taps:
            if i!=j:continue
            cl.require(y.grad is not None and y.grad.shape[0]==k.shape[0],'tap VJP')
            p=y.grad.T@k
            total.add_(p)
            vectors.append(float(p.norm()))
        norm=float(grad[i].norm())
        rel=float((total-grad[i]).norm())/max(norm,1e-12)
        cl.require(norm>0 and rel<1.e-4,'gradient sum')
        report[i]=dict(calls=len(vectors),products=vectors,norm=norm,relative=rel)
    return report


def gradient_start(m,inputs,loss):
    tick=time.perf_counter()
    score=0.
    total_inputs=sum(n for tree,indices,n in inputs)
    total={}
    for b,(tree,indices,n) in enumerate(inputs):
        g,value,_,check=full_grad(m,tree,lambda h:loss(h,indices),verify=b==0)
        if b==0:taps=check
        score+=value*n/total_inputs
        if not total:total={i:v.mul_(n/total_inputs) for i,v in g.items()}
        else:
            for i,v in g.items():total[i].add_(v,alpha=n/total_inputs)
        del g
    pre=time.perf_counter()
    result={}
    details={}
    for i,g in total.items():
        u,s,v=t.linalg.svd(g,full_matrices=False)
        cl.require(bool(t.isfinite(s).all()) and s[3]>0,'no gradient rank')
        target=.001*float(m.attention.layers[i].norm())
        result[i]=(u[:,:4].clone().contiguous(),s[:4].clone(),v[:4].clone().contiguous(),target)
        details[i]=dict(singular=s[:4].tolist(),fraction=float((s[:4].norm()/s.norm())**2),target=target)
        del u,s,v
    info=dict(taps=taps,energy=details,initial=score,inputs=total_inputs,
              matrix_grad_bytes=sum(v.nbytes for v in total.values()),
              model_s=pre-tick,svd_s=time.perf_counter()-pre)
    return result,total,info


def lr(step,total=24):
    cl.require(step in range(total),'schedule')
    return .5*(1+math.cos(math.pi*step/total))


def adam(values,rate):
    return t.optim.AdamW(list(values),lr=rate,betas=(.9,.999),eps=1e-8,
                         weight_decay=.001,foreach=False)


def quantize(p,axis):
    sc=p.detach().abs().amax(dim=axis,keepdim=True)/127
    sc=t.where(sc==0,t.ones_like(sc),sc)
    q=t.round(p.detach()/sc).clamp(-127,127).to(t.int8)
    return q,sc


def project(p,axis):
    q,s=quantize(p,axis)
    return q.float()*s+(p-p.detach())


class LowRank:
    def __init__(self,start,rank,byte,rate=.002):
        self.param={}
        self.rank=rank
        self.byte=byte
        self.rate=rate
        for i,(u,s,v,scale) in start.items():
            mag=(s[:rank]*(scale/s[:rank].norm())).sqrt()
            a=(mag[:,None]*v[:rank]).contiguous().requires_grad_()
            b=(-u[:,:rank]*mag).contiguous().requires_grad_()
            self.param[i]=(a,b)
        self.opt=adam([v for a,b in self.param.values() for v in (a,b)],rate)

    def current(self):
        if not self.byte:return self.param
        return {i:(project(a,1),project(b,0)) for i,(a,b) in self.param.items()}

    def update(self,m,tree,objective,step):
        self.opt.zero_grad(set_to_none=True)
        with t.enable_grad():
            val,counts=objective(features(m,tree,[self.current()]))
            val.backward()
        norm=math.sqrt(math.fsum(float(x.grad.norm())**2 for ab in self.param.values() for x in ab))
        cl.require(math.isfinite(norm),'adapter derivative')
        eta=self.rate*lr(step)
        self.opt.param_groups[0]['lr']=eta
        self.opt.step()
        return dict(loss=float(val.detach()),measure=counts,grad=norm,lr=eta)


class Lifting:
    def __init__(self,m,full,schemas,rate=1.5):
        self.spec=schemas
        self.param={}
        self.rate=rate
        self.start_check={}
        for i,(u,s,v,mag) in full.items():
            schema=schemas[i]
            n,p=cl.OPTIONS[schema.layout]
            col=u[:,0].double().reshape(n,-1).mean(1)
            vec=t.zeros(n+5*p,dtype=t.float64)
            vec[:n]=t.clamp(col/col.square().mean().sqrt()*32,-127,127)
            # At identity the top left singular vector seeds the row values.
            # The exact full gradient, not its rank-four approximation, is passed to start().
            self.param[i]=vec
        self.opt=None

    def start(self,m,grads):
        for i,x in self.param.items():
            _,d,skipped=self.spec[i].pull(m.attention.layers[i],grads[i],x)
            cl.require(d.norm()>0,'inactive start')
            self.start_check[i]=dict(gradient=float(d.norm()),excluded=skipped)
            x.sub_(self.rate*d.sign()).clamp_(-127,127)
            x.requires_grad_(True)
        self.opt=adam(self.param.values(),self.rate)

    def packet(self):
        return cl.encode([self.spec[i].pack(self.param[i]) for i in SITES])

    def update(self,m,rt,tree,objective,step):
        cl.require(not rt.active,'weights in use')
        self.opt.zero_grad(set_to_none=True)
        with rt.lock:
            applied=rt.move([self.packet()])
            try:
                adj,val,out,_=full_grad(m,tree,objective)
            finally:
                reverted=rt.move([])
        norm2=0.
        for i,g in adj.items():
            _,d,skip=self.spec[i].pull(m.attention.layers[i],g,self.param[i])
            cl.require(skip==applied['counts'][i][2],'eligibility')
            norm2+=float(d.square().sum())
            self.param[i].grad=d
        eta=self.rate*lr(step)
        self.opt.param_groups[0]['lr']=eta
        self.opt.step()
        with t.no_grad():
            for x in self.param.values():x.clamp_(-127,127)
        return dict(loss=val,measure=out,grad=math.sqrt(norm2),lr=eta,
                    install_ns=applied['total_ns'],return_ns=reverted['total_ns'])
