"""Read disjoint output scores and change only competing rows before the model's usual cap."""
from hashlib import sha256
import math
import struct
import torch as t
from mask import check
from common import raw
from call_language import BAR,EQ,END

READ=84
WRITE=64
FLAGS=41
MODES=('native','permuted','random','repeat','static','context')
HEADER=struct.Struct('<4sBBHHHH')


def choices(sequences,stop):
    options={}
    for s in sequences:
        for j,x in enumerate((*s,stop)):
            options.setdefault(s[:j],set()).add(x)
    return {x for group in options.values() if len(group)>1 for x in group}


def inventory(lang):
    tokens=list(lang.labels)
    targets=choices(tokens,EQ)|{BAR,END}
    for d in lang.actions:
        group=[s for s,i in lang.actions[d]]
        targets.update(choices(group,BAR))
        tokens.extend(group)
    parts=[w for name in lang.schema.decode().split() for w in name.split('_')]
    tokens.extend(lang.tokens(' '+s) for s in parts)
    readers={x for s in tokens for x in s}-targets
    check(len(readers)==READ and len(targets)==WRITE and not readers&targets,'alphabet')
    return sorted(readers),sorted(targets)


def anchors(lang,mode,head):
    r,w=inventory(lang)
    if mode=='context':r=[]
    if mode=='repeat':r=w+r[:READ-WRITE]
    if mode=='random':
        used=set(r+w)
        def keys():
            for i in range(10000):
                v=int.from_bytes(sha256(b'ST15-arbitrary'+i.to_bytes(4,'big')).digest()[:8],'little')%200000
                if v not in used:
                    used.add(v)
                    yield v
        from itertools import islice
        r=list(islice(keys(),READ))
    mat=head[t.tensor(r,dtype=t.long)].float()
    if mode=='permuted':
        order=sorted(range(mat.shape[1]),key=lambda i:sha256(b'ST15-axis'+i.to_bytes(4,'big')).digest())
        mat=mat[:,order].contiguous()
    check(mode=='repeat' or not set(r)&set(w),'disjoint')
    return mat,t.tensor(w)


def width(mode):
    return 0 if mode=='context' else READ if mode=='static' else 2*READ


def evidence(mode,v,h,h0):
    def select(x):
        return x@v.T
    return select(h) if mode in ('context','static') else t.cat((select(h),select(h0)),1)


def features(x,state,mean,std):
    stage,condition=state.unbind(1)
    pos=t.where(stage==1,condition-4,6+(condition-10)//2)
    check(bool(((pos>=0)&(pos<38)).all()),'operation')
    a=t.nn.functional.one_hot(stage-1,3)
    b=t.nn.functional.one_hot(pos,38)
    return t.cat([(x-mean)/std/math.sqrt(READ),a.float(),b.float()],1)


def mapping(ids,w,state):
    gate=state[:,0]==3
    j=t.searchsorted(w,ids).clamp_max(WRITE-1)
    on=(w[j]==ids)&(~gate[:,None]|(ids==BAR)|(ids==END))
    check(((ids<0)|gate[:,None]|on).all().item(),'unseen choice')
    return t.where(on,j,WRITE)


def pack(schema,mode,stats,matrix):
    # statistics and row scales are part of the wire bytes
    d=width(mode)
    rows=matrix.detach().to(t.float32)
    scale=(rows.abs().amax(1)/127).clamp_min(2.**-14).half()
    q=(rows/scale[:,None].float()).round().clamp(-127,127).to(t.int8)
    mean,std=[s.half()for s in stats]
    check(mean.shape==std.shape==(d,) and rows.shape==(WRITE,d+FLAGS),'shapes')
    check(all(t.isfinite(v).all()for v in (mean,std,scale,rows)) and (std>0).all(),'numbers')
    header=HEADER.pack(b'SHC1',MODES.index(mode),1,WRITE,d,FLAGS,len(schema))
    msg=header+schema+b''.join(bytes(raw(v.contiguous()))for v in (mean,std,scale,q))
    check(len(msg)+32<=16384,'packet limit')
    return msg+sha256(msg).digest()


def unpack(schema,mode,b):
    d=width(mode)
    n=HEADER.size+len(schema)
    k=n+4*d+2*WRITE
    expected=HEADER.pack(b'SHC1',MODES.index(mode),1,WRITE,d,FLAGS,len(schema))
    check(len(b)==k+WRITE*(d+FLAGS)+32<=16384 and b[:n]==expected+schema and
          sha256(b[:-32]).digest()==b[-32:],'identity')
    h=t.frombuffer(bytearray(b[n:k]),dtype=t.float16).float()
    mean,std,scale=h[:d],h[d:2*d],h[2*d:]
    q=t.frombuffer(bytearray(b[k:-32]),dtype=t.int8).view(WRITE,d+FLAGS)
    check(t.isfinite(h).all() and (std>0).all() and (scale>0).all() and (q>-128).all(),'scale')
    return (mean,std),q.float()*scale[:,None]
