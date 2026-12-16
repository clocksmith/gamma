"""Small, external CPU interventions. A decoded program is the entire treatment."""
from contextlib import contextmanager
from hashlib import sha256
import struct

import torch as t

from mask import check, source, decode
from common import NAMES, SHAPES, raw
from mediation import TRACE

# Order and addressing are part of the format. No private lookup table.
SHARING={
    'attention': (SHAPES[:3],[(i,f,f) for i in range(24) for f in range(3)]),
    'middlekv': (SHAPES[1:3],[(i,f,f-1) for i in range(6,18) for f in (1,2)]),
    'gate': (SHAPES[3:],[(i,3,0) for i in range(24)]),
    'down': ([(2304,1152)]*4,[(i,4,i//6) for i in range(24)]),
}
KINDS=(*SHARING,'bias','intbias','logit')
HEADER=struct.Struct('<4sBBH')


def packet(kind,payload,passes=3):
    pre=HEADER.pack(b'S15P',KINDS.index(kind),passes,len(payload))+payload
    check(len(pre)+32<=16384,'budget')
    return pre+sha256(pre).digest()


def unpack(blob,kind,passes):
    check(40<len(blob)<=16384 and packet(kind,blob[8:-32],passes)==blob,'packet identity')
    data=bytearray(blob[8:-32])
    def take(n,dtype):
        nonlocal data
        size=n*dtype.itemsize
        z=t.frombuffer(data[:size],dtype=dtype).float()
        data=data[size:]
        check(len(z)==n and bool(t.isfinite(z).all()),'packet number')
        return z
    result={}
    if kind in SHARING:
        shapes,addresses=SHARING[kind]
        pairs=[(take(r,t.int8),take(c,t.int8)) for r,c in shapes]
        for (i,f,j),a in zip(addresses,take(len(addresses),t.float32),strict=True):
            result[i,f]=(*pairs[j],a)
    else:
        if kind=='intbias':
            codes=take(24*128,t.int8).view(24,128)
            shift=take(24,t.int16)
            check(bool(((shift>=-24)&(shift<=0)).all()),'bias scale')
            table=codes*2.**shift[:,None]
        else:
            table=take(24*128,t.float32).view(24,128)
        result.update(enumerate(table,18))
    check(not data,'trailing bytes')
    return result


def rms(x):
    return float(x.detach().double().square().mean().sqrt())


class Fit:
    def __init__(self,session,kind,seed,warm=False):
        self.kind=kind
        self.passes=2 if warm else 3
        rng=t.Generator().manual_seed(seed)
        self.pairs=[]
        groups=[]
        if kind in SHARING:
            shapes,addresses=SHARING[kind]
            if warm:
                check(kind=='attention','refit family')
                p=decode(source())
            for f,shape in enumerate(shapes):
                pair=[]
                for k,n in enumerate(shape):
                    a=(t.frombuffer(bytearray(p.factors[f][k]),dtype=t.int8).float()
                       if warm else (32*t.randn(n,generator=rng)).round().clamp(-127,127))
                    check(len(a)==n and rms(a)>0,'factor')
                    pair.append(a.requires_grad_())
                    groups.append(dict(params=[a],lr=.06*rms(a)))
                self.pairs.append(pair)
            units=[]
            for i,f,j in addresses:
                sd=.02 if f==4 else float(session.weights[4*i+f].std())
                a,b=self.pairs[j]
                units.append(.01*sd/(rms(a)*rms(b)))
            self.unit=t.tensor(units)
            self.beta=t.zeros_like(self.unit)
            if warm:
                self.beta=t.tensor([p.sites[4*i+f][0]/2**38 for i,f,j in addresses])/self.unit
            groups.append(dict(params=[self.beta.requires_grad_()],lr=.12))
        else:
            check(kind in ('bias','logit') and not warm,'table training')
            self.beta=t.zeros(24,128,requires_grad=True)
            groups.append(dict(params=[self.beta],lr=.005 if kind=='bias' else .05))
        self.leaves=[g['params'][0] for g in groups]
        self.opt=t.optim.Adam(groups,eps=1.e-9,foreach=False)

    @t.no_grad()
    def blob(self):
        data=b''.join(bytes(raw(v.round().clamp(-127,127).to(t.int8))) for p in self.pairs for v in p)
        data+=bytes(raw(self.unit*self.beta if self.pairs else self.beta))
        return packet(self.kind,data,self.passes)

    @t.enable_grad()
    def training(self,blob):
        # Exact forward values from the bytes. Only backward uses real latent codes.
        values=unpack(blob,self.kind,self.passes)
        if self.pairs:
            for k,(i,f,j) in enumerate(SHARING[self.kind][1]):
                u,v,a=values[i,f]
                b,c=self.pairs[j]
                values[i,f]=(u+(b-b.detach()),v+(c-c.detach()),
                             a+self.unit[k]*(self.beta[k]-self.beta[k].detach()))
        else:
            for slot,b in enumerate(self.beta,18):
                values[slot]=values[slot]+(b-b.detach())
        return values

    @t.no_grad()
    def update(self):
        norms=[float(x.grad.norm()) for x in self.leaves]
        grad=float(t.nn.utils.clip_grad_norm_(self.leaves,1.,error_if_nonfinite=True))
        check(grad>0 and norms[-1]>0,'dead intervention')
        self.opt.step()
        if self.pairs:
            for v in self.leaves[:-1]:
                v.clamp_(-127,127)
            self.beta.clamp_(-4,4)
        elif self.kind=='bias':
            self.beta.sub_(self.beta.mean(1,keepdim=True))
        return dict(gradient=grad,parts=norms,peak=float(self.beta.abs().max()))


def quantized(blob):
    b=t.stack(list(unpack(blob,'bias',3).values()))
    shift=(b.abs().amax(1).clamp_min(1.e-15)/127).log2().ceil().clamp(-24,0).to(t.int16)
    q=(b/(2.**shift.float()[:,None])).round()
    check(bool((q.abs()<=127).all()),'quantization clipping')
    return packet('intbias',bytes(raw(q.to(t.int8)))+bytes(raw(shift)))


def correction(x,z,params):
    r,g,a=params
    return z+(x@g)[:,None]*(a*r)


def experts(api,x,w,i,ids,override):
    def mat(a,up):
        pre='mlp.experts.'+('gate_up_proj' if up else 'down_proj')
        outer=w[pre+'_amax']/w[pre+'_outer_scale_denominator'] if i<20 else api.fp8
        return api.Packed.apply(a.contiguous(),ids,w[pre],w[pre+'_scale'],outer,up,i<20)
    both=mat(x,True)
    g,u=both[:,::2],both[:,1::2]
    h=4*(g/4).tanh()*g.sigmoid()*25*(u/25).tanh()
    out=mat(h,False)
    if override is not None:
        out=correction(h,out,override)
    return out.reshape(len(x),8,2304)


def lower(api,x,w,i,slot,kind,program,tau,trace):
    z=x@w['mlp.gate.weight'].T
    if kind=='gate':
        z=correction(x,z,program[i,3])
    if kind=='logit' and slot in program:
        z=z+program[slot]
    s=z.sigmoid()
    b=w['mlp.gate.e_score_correction_bias']
    moved=kind in ('bias','intbias') and slot in program
    if moved:
        b=b+program[slot]
    rank=s+b
    order=t.argsort(rank,descending=True,stable=True)
    ids=order[:,:8].contiguous()
    if trace is not None:
        trace(slot,ids)
    p=s.gather(1,ids)
    weight=8*p/p.sum(1,keepdim=True)
    y=experts(api,x,w,i,ids,program.get((i,4)))
    out=(y*weight.unsqueeze(2)).sum(1)
    if tau is not None and (moved or kind=='gate' or (kind=='logit' and slot in program)):
        # Extra eight experts run only for the surrogate. Hard selection and
        # normalized probabilities above are the actual forward computation.
        with t.no_grad():
            others=experts(api,x,w,i,order[:,8:16].contiguous(),None)
            vectors=t.cat([y.detach(),others],dim=1)
            top=order[:,:16]
            base=s.gather(1,top)
        local=rank.gather(1,top)
        cutoff=((local[:,7:8]+local[:,8:9])*.5).detach()
        soft=((local-cutoff)/tau).sigmoid()*base
        soft=8*soft/soft.sum(1,keepdim=True)
        out=out+((soft-soft.detach()).unsqueeze(2)*vectors).sum(1)
    return out


@contextmanager
def bind(session,kind,program,tau=None,trace=None,passes=3):
    m,a,s=session.model,session.model.attention,session.serve
    check('read' not in vars(a) and s.public is None and not hasattr(m,'history'),'busy')
    route=kind not in ('attention','middlekv')
    normal,fast,read=s.normal,s.faster,a.read
    count=0
    def correction_read(x,i,key):
        z=read(x,i,key)
        if key in NAMES[:3]:
            site=i,NAMES.index(key)
            if site in program:
                z=correction(x,z,program[site])
        return z
    def replace(model,x,w,i):
        nonlocal count
        slot=count%48
        check(i==TRACE[slot] and model is m,'slot')
        count+=1
        return lower(s.api,x,w,i,slot,kind,program,tau,trace)
    try:
        if route:
            check(passes==3,'unexpected route schedule')
            s.normal=type('BoundFull',(normal,),dict(moe=replace))
            s.faster=type('BoundIncremental',(fast,),dict(moe=replace))
        else:
            a.read=correction_read
        yield
        if route:
            check(count>0 and count%48==0,'partial pass')
    finally:
        if not route:
            del a.read
        s.normal,s.faster=normal,fast
        check(not hasattr(m,'history'),'cache')
