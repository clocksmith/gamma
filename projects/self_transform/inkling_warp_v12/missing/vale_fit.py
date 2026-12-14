"""Direct recurrent fitting of mutually exclusive and joint programs."""
from __future__ import annotations
from dataclasses import dataclass
import math
import torch as t
import numpy as np
import derivative as d
import group_fit as gf
import backprop as bp
from vale_packet import SITES,SPAN,Instruction,H,RULES,encode,bands,require

BANDS={name:t.from_numpy(bands(config.bands)) for name,config in RULES.items()}


@dataclass(frozen=True)
class Scheme:
    site:int
    name:str
    axis:int=0
    shift:int=2

    @property
    def chosen(self):return RULES[self.name]

    @property
    def mode(self):return self.chosen.mode

    @property
    def size(self):return 1344+(H-384)*int(self.chosen.rows)

    def pack(self,theta):
        require(theta.shape==(self.size,) and bool(t.isfinite(theta).all()),'shape')
        raw=theta.detach().clamp(-127,127)
        if self.chosen.rows:
            _,mag=gf.quantized_rows(raw[:H])
            flags=np.packbits((raw[:H]<0).numpy(),bitorder='little')
            rows=flags.tobytes()+mag.to(t.uint8).numpy().tobytes()
            raw=raw[H:]
        else:rows=b''
        code=d.quantized(raw).to(t.int8).numpy().tobytes()
        return Instruction(self.site,self.name,self.shift,rows+code).check()

    def params(self,theta,start,end,discrete):
        z=theta.double()
        r=self.chosen
        if r.rows:
            rows=z[:H]
            if discrete:rows=gf.quantized_rows(rows)[0]
            rows=rows[start:end,None]*4
            z=z[H:]
        else:
            rows=z.new_zeros((end-start,1))
        if discrete:z=d.quantized(z.clamp(-127,127))
        width=H//r.spans
        require(0<=start<end<=H and start//width==(end-1)//width,'misaligned tile')
        terms=z.view(r.spans,r.bands,len(r.fields))[start//width].index_select(0,BANDS[self.name])
        filled={k:terms[:,j] for j,k in enumerate(r.fields)}
        zero=terms.new_zeros(1024)
        return rows,tuple(filled.get(k,zero) for k in range(5))

    tile=d.Schema.tile
    expected=gf.Spec.expected

    def pull(self,w,g,theta,discrete=True):
        require(w.shape==g.shape and w.shape[1]==3072 and 0<len(w)<=H and theta.shape==(self.size,),'shape')
        require(SPAN%d.TILE==0,'tiles cross spans')
        low,high=gf.INDEX[0]
        v=theta.detach().double().requires_grad_()
        terms=[]
        skipped=0
        for j in range(0,len(w),d.TILE):
            with t.enable_grad():
                x,y,ok=self.tile(w.detach()[j:j+d.TILE],v,(low,high),j,discrete)
                cot=g.detach()[j:j+d.TILE]
                loss=(x.double()*cot.index_select(1,low)).sum()+(y.double()*cot.index_select(1,high)).sum()
                skipped+=int((~ok).sum())
                terms.append(float(loss.detach()))
                loss.backward()
        require(v.grad is not None and bool(t.isfinite(v.grad).all()),'gradient')
        return math.fsum(terms),v.grad,skipped


class Learner(bp.Lifting):
    def __init__(self,start,kind):
        require(kind in RULES and tuple(sorted(start))==SITES,'arm')
        self.spec={k:Scheme(k,kind) for k in SITES}
        self.param={}
        self.rate=1.5
        self.start_check={}
        for k,(u,_,_,_) in start.items():
            z=t.zeros(self.spec[k].size,dtype=t.float64)
            if RULES[kind].rows:
                col=u[:,0].double()
                z[:H]=t.clamp(col/col.square().mean().sqrt()*32,-127,127)
            self.param[k]=z
        self.opt=None

    def packet(self):
        return encode([self.spec[k].pack(self.param[k]) for k in SITES])

    compare=gf.Learner.compare


def objective(method,m,which,batch,ordinary,labels,diagnostic):
    if method=='B2':
        return which.criterion(m,batch,ordinary,labels,diagnostic)
    require(method=='weighted','unknown objective')
    # Keep every vocabulary competitor. Repeating a row's loss 31 additional
    # times gives it the stated weight of 32 without a 32-fold vocabulary copy.
    plan,_=which.pack(batch)
    indices=[p[0] for p in plan]
    require(len(set(indices))==len(indices)>0 and all(int(labels[p])==y for p,_,y in plan),'split targets')
    def evaluate(h):
        average,n=ordinary(h,labels)
        decision,_=ordinary(h[indices],labels[indices])
        diagnostic.update(ordinary=float(average.detach()),split=float(decision.detach()),splits=len(indices))
        return (len(labels)*average+31*len(indices)*decision)/(len(labels)+31*len(indices)),n
    return evaluate
