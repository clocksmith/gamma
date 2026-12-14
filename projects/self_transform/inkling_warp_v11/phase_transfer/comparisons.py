"""Matched LoRA, text-free and compressed alternatives, excluding any assessment labels."""
import hashlib
import math
from pathlib import Path
import time

import numpy as np
import torch as t
from torch.nn import functional as F
from actor import rows_hash
import alternatives as alt
import controls
import learn
from learn import capped
from shell import need
from turns import states_of,sha
from bench import write

K,D=56,2304
RANKS=(4,8,56)
PACKED=((6,8),(13,4))
ADAPTERS=tuple(method+str(rank) for rank in RANKS for method in ('rr','warm','adam'))+(
    'float6','byte6','float13','four13','qat13')
WEIGHT=('bf_sign','four')
ALPHABETS=('e8','four','bare4')
OTHER=('binary','ridge','neighbors','bf_sign')
ROSTER=ADAPTERS+ALPHABETS+OTHER


def configure():
    # Adapt only these routines' output dimension in the isolated 56-way process.
    learn.K=controls.K=K
    t.set_grad_enabled(False)


def checked_quant(x,axis=1):
    need(axis in (0,1))
    s=(x.detach().abs().amax(axis,keepdim=True)/7).clamp_min(1e-30)
    approx=(x.detach()/s).round().clamp(-7,7)*s
    return approx+(x-x.detach())


def aware(h,y,w,init,lr):
    """Same schedule, rank and regression start as four13, STE through both rounded factors."""
    rank=13
    a=init[0][:rank].clone()
    b=init[1][:,:rank].clone()
    raw=h@w.T
    trace=[]
    with t.enable_grad():
        a.requires_grad_()
        b.requires_grad_()
        optimizer=t.optim.AdamW([a,b],lr=lr,weight_decay=.001,foreach=False)
        for i in range(learn.STEPS+1):
            scores=capped(raw+((h@checked_quant(a).T)@checked_quant(b,0).T))
            v=F.cross_entropy(scores,y)
            need(math.isfinite(float(v.detach())))
            if i%10==0:
                trace.append([i,v.detach().item(),(scores.argmax(1)==y).sum().item()])
            if i==learn.STEPS:
                break
            optimizer.zero_grad(set_to_none=True)
            v.backward()
            optimizer.param_groups[0]['lr']=lr*(.1+.9*math.cos(i*math.pi/(2*learn.STEPS))**2)
            optimizer.step()
    return a.detach(),b.detach(),trace


def memory_fit(root,h,y,k):
    return controls.envelope(root,b'VOTE',k,32,h.numpy().tobytes()+y.byte().numpy().tobytes())


def nearest(root,wire):
    kind,n,bits,body=controls.unpack(root,wire)
    need(kind==b'VOTE' and n in (0,1,4,8) and bits==32 and len(body)==448*(D*4+1))
    x=t.frombuffer(bytearray(body[:-448]),dtype=t.float).reshape(448,D)
    y=t.frombuffer(bytearray(body[-448:]),dtype=t.uint8).long()
    center=x.mean(0)
    normalized=F.normalize(x-center)
    if n==0:
        centroids=F.normalize(F.one_hot(y,K).float().T@normalized)
        return lambda h:(h-center)@centroids.T,centroids.nbytes+center.nbytes
    def run(h):
        scores=F.normalize(h-center)@normalized.T
        top=scores.topk(n,dim=1)
        return t.zeros(len(h),K).scatter_add_(1,y[top.indices],t.softmax(top.values*20,1))
    return run,normalized.nbytes+center.nbytes+y.nbytes


def sign_wire(root,flips):
    raw=np.packbits(flips.numpy(),bitorder='little').tobytes()
    return controls.envelope(root,b'SIGN',K,1,raw)


def flips_of(root,wire):
    kind,r,b,raw=controls.unpack(root,wire)
    need((kind,r,b,len(raw))==(b'SIGN',K,1,K*D//8))
    q=np.unpackbits(np.frombuffer(raw,dtype='u1'),bitorder='little')
    return q.reshape(K,D).astype('<u2')<<15


def materialize(key,root,wire,base,fields,ids):
    """Controls consuming the actual model, a raw reading slot, or a decoded side array."""
    if key in ALPHABETS:
        cmd=alt.commands(root,ids,key,wire)
        if key=='four':
            w=alt.code4(*alt.split(fields),cmd)
            return t.from_numpy(w).view(t.bfloat16)
        return t.from_numpy(alt.dot_weights(None,key,cmd))
    if key=='bf_sign':
        return t.from_numpy(base^flips_of(root,wire)).view(t.bfloat16)
    raise KeyError(key)


def scorer(key,root,wire,words,ids,fields=None):
    if key in ADAPTERS+('binary','ridge'):
        return controls.load_model(root,wire,t.from_numpy(words).view(t.bfloat16).float())
    if key=='neighbors':
        return nearest(root,wire)
    if key=='four' and fields is None:
        fields=states_of(words)
    v=materialize(key,root,wire,words,fields,ids)
    return (lambda h:capped(h@v.float().T)),v.nbytes


def fit_baselines(head,ids,root,x,y,xv,yv,out,emit):
    configure()
    need(x.shape==(448,D) and xv.shape==(224,D) and len(ids)==K)
    original=head.view(t.uint16).numpy()[list(ids)]
    need(sha(original)==root)
    w=t.from_numpy(original).view(t.bfloat16).float()
    fields=states_of(original)
    options={name:[] for name in ROSTER}
    def candidate(name,wire,seconds,history=None):
        tick=time.monotonic()
        fn,active=scorer(name,root,wire,original,ids,fields)
        pred=fn(x)
        val=fn(xv)
        need(t.isfinite(pred).all() and t.isfinite(val).all())
        sel=int((val.argmax(1)==yv).sum())
        card=dict(name=name,option=i,seconds=seconds,train=int((pred.argmax(1)==y).sum()),
                  selected=sel,packet=sha(wire),nbytes=len(wire),active=active)
        if name in WEIGHT+('e8',):
            if name=='e8':
                a=alt.pack_row(original,alt.commands(root,ids,name,wire))
            else:
                a=materialize(name,root,wire,original,fields,ids).view(t.uint16).numpy()
            card['deployed']=sha(a)
        if history is not None:
            card['trace']=history
        card['selection_time']=time.monotonic()-tick
        need(seconds+card['selection_time']<300 and len(options[name])==i,'fit budget')
        if not options[name] or sel>max(q['selected'] for q in options[name]):
            (out/(name+'.bin')).write_bytes(wire)
        options[name].append(card)
        emit('control',**card)
    for i,lam in enumerate(learn.LAM):
        tick=time.monotonic()
        center,d=learn.train_vectors(x,y,lam)
        prep=time.monotonic()-tick
        for key in ('binary','ridge','bf_sign'):
            tick=time.monotonic()
            if key=='binary':
                flips=learn.sign_bits(t.ones_like(w),center,d)
                wire=controls.encode_classifier(root,1-2*flips.float())
            elif key=='ridge':
                wire=controls.encode_classifier(root,d,-d@center)
            else:
                wire=sign_wire(root,learn.sign_bits(w,center,d))
            candidate(key,wire,prep+time.monotonic()-tick)
        tick=time.monotonic()
        blob=memory_fit(root,x,y,(0,1,4,8)[i])
        candidate('neighbors',blob,time.monotonic()-tick)
        tick=time.monotonic()
        init=learn.regression(x,y,w,lam)
        regtime=time.monotonic()-tick
        lr=learn.RATES[i]
        for r in RANKS:
            tick=time.monotonic()
            raw=controls.encode_factors(root,init[0][:r],init[1][:,:r],32)
            candidate('rr'+str(r),raw,regtime+time.monotonic()-tick)
            for tag,base in [('warm',init),('adam',None)]:
                tick=time.monotonic()
                a,b,hist=learn.optimize(x,y,w,r,lr,base)
                wire=controls.encode_factors(root,a,b,32)
                candidate(tag+str(r),wire,(regtime if base else 0)+time.monotonic()-tick,hist)
        for r,bits in PACKED:
            tick=time.monotonic()
            a,b,hist=learn.optimize(x,y,w,r,lr,init)
            cost=regtime+time.monotonic()-tick
            for width,name in [(32,'float'+str(r)),(bits,'byte6' if bits==8 else 'four13')]:
                tick=time.monotonic()
                wire=controls.encode_factors(root,a,b,width)
                candidate(name,wire,cost+time.monotonic()-tick,hist)
        tick=time.monotonic()
        a,b,hist=aware(x,y,w,init,lr)
        wire=controls.encode_factors(root,a,b,4)
        candidate('qat13',wire,regtime+time.monotonic()-tick,hist)
        for name in ALPHABETS:
            tick=time.monotonic()
            cmd,log=alt.fit(x.numpy(),y.numpy(),fields,name,lam)
            wire=alt.packet(root,ids,name,cmd)
            candidate(name,wire,time.monotonic()-tick,log)
    chosen={n:max(options[n],key=lambda q:q['selected']) for n in ROSTER}
    need(all(len(choices)==4 for choices in options.values()))
    for n,rec in chosen.items():
        need(sha((out/(n+'.bin')).read_bytes())==rec['packet'])
    write(dict(options=options,chosen=chosen),out/'other.json')
    return chosen
