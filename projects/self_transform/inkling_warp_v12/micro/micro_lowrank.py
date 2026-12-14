"""Three rank-one controls, all 492 bytes including the six scales and envelope."""
from __future__ import annotations
import struct,math
import numpy as np
import torch as t
import backprop as bp
import compact as co
from micro_pair import SIZE,require,HEADER,SITES,PIN,sha

CODES={'block':b'BK12','sparse':b'SP12','seed':b'FD12'}
SIGNS=(768,384)
WIDTHS=(3072,2304)


def reduce(x,side,mode):
    p=x.detach().reshape(-1)
    require(bool(t.isfinite(p).all()),'nonfinite factor')
    if mode=='seed':return co.quant8(x)
    if mode=='block':
        q=p.reshape(SIGNS[side],-1).mean(1)
        return co.fdscale(q.abs().mean()),(q>=0).to(t.uint8)
    require(mode=='sparse','family')
    cols=p.reshape(48,-1)
    index=cols.abs().argmax(1)
    value=cols[t.arange(48),index]
    scale=co.fdscale(value.abs().max()/31)
    coeff=(value/scale).round().clamp(-31,31).long()
    return scale,(index+((coeff&63)<<6))


def reconstruct(s,c,side,mode,seed=None):
    shape=co.SHAPES[side]
    if mode=='block':
        v=s*(c.float()*2-1).repeat_interleave(WIDTHS[side]//SIGNS[side])
    elif mode=='sparse':
        ix=c&63
        val=c>>6
        require(bool((ix<WIDTHS[side]//48).all()) and bool((val!=32).all()),'sparse location')
        v=t.zeros((48,WIDTHS[side]//48),dtype=t.float32)
        v[t.arange(48),ix]=s*t.where(val>=32,val-64,val).float()
    else:
        require(seed is not None and c.numel()==72,'seeded coefficient')
        v=seed[:WIDTHS[side]]*co.transform(co.thin(c*s,72))[:WIDTHS[side]]
    return v.reshape(shape)


def emit(x,side,mode):
    s,c=reduce(x,side,mode)
    if mode=='block':body=np.packbits(c.numpy(),bitorder='little').tobytes()
    elif mode=='sparse':
        a,b=c.reshape(-1,2).numpy().astype('<u4').T
        body=(a+(b<<12)).astype('<u4').view('u1').reshape(-1,4)[:,:3].tobytes()
    else:body=c.numpy().tobytes()
    return struct.pack('<e',float(s))+body


def unpack(raw):
    require(type(raw)==bytes and len(raw)==SIZE and raw[-32:]==sha(raw[:-32]),'adapter checksum')
    kind,version,rank,sites,pin=HEADER.unpack_from(raw)
    require(kind in CODES.values() and (version,rank,sites,pin)==(1,1,3,PIN[:8]),'adapter type')
    mode=next(k for k,v in CODES.items() if v==kind)
    pos=HEADER.size
    result={}
    for k in SITES:
        pair=[]
        for side in range(2):
            s=struct.unpack_from('<e',raw,pos)[0]
            require(math.isfinite(s) and s>0,'scale')
            pos+=2
            width=SIGNS[side]//8 if mode=='block' else 72
            q=np.frombuffer(raw,dtype='u1',count=width,offset=pos).copy()
            pos+=width
            seed=None
            if mode=='block':
                c=t.from_numpy(np.unpackbits(q,bitorder='little'))
            elif mode=='sparse':
                a=np.pad(q.reshape(-1,3),((0,0),(0,1))).view('<u4').ravel().astype('i8')
                c=t.from_numpy(np.stack((a&4095,a>>12),1).ravel())
            else:
                c=t.from_numpy(q.view('i1'))
                require(bool((c!=-128).all()),'seeded coefficient')
                seed=co.sign(k,side)
            x=reconstruct(s,c,side,mode,seed)
            require(bool(t.isfinite(x).all()) and x.is_contiguous(),'bad reconstruction')
            pair.append(x)
        result[k]=tuple(pair)
    require(pos==len(raw)-32,'trailing data')
    return result


class Adapter(bp.LowRank):
    def __init__(self,start,mode,rate=.002):
        super().__init__(start,1,False,rate)
        self.mode=mode
        self.masks={}
        if mode=='seed':
            self.masks={(k,j):co.sign(k,j) for k in SITES for j in range(2)}
            self.param={k:tuple(co.embed(x.detach(),self.masks[k,j])[:72].clone().requires_grad_()
                                for j,x in enumerate(pair)) for k,pair in self.param.items()}
            self.opt=bp.adam([v for ab in self.param.values() for v in ab],rate)

    def current(self):
        def one(x,k,j):
            s,c=reduce(x,j,self.mode)
            if self.mode=='seed':
                # Backpropagate through the linear synthesis with straight-through coefficients.
                val=s*c.float()+(x-x.detach())
                return reconstruct(1.,val,j,self.mode,self.masks[k,j])
            return reconstruct(s,c,j,self.mode)+(x-x.detach())
        return {k:tuple(one(v,k,j) for j,v in enumerate(pair)) for k,pair in self.param.items()}

    def packet(self):
        h=HEADER.pack(CODES[self.mode],1,1,3,PIN[:8])
        raw=h+b''.join(emit(v,j,self.mode) for k in SITES for j,v in enumerate(self.param[k]))
        require(len(raw)==SIZE-32,'length')
        return raw+sha(raw)

    def compare(self):
        packet=self.packet()
        current=self.current()
        v=unpack(packet)
        for k in SITES:
            for y,z in zip(current[k],v[k]):
                require(t.equal(y.view(t.int32),z.view(t.int32)),'image differs from adapter')
        return dict(sha=sha(packet).hex(),expanded=sum(p.nbytes for ab in v.values() for p in ab),
                    masks=sum(x.nbytes for x in self.masks.values()))
