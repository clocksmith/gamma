"""Select settings on the secondary training subset. No assessment inputs."""
import hashlib
import json
import time

import torch as t

from bitcode import D,K,pack,expanded
import controls as ctrl
from learn import LAM,RATES,RANKS,capped,optimize,sign_bits,train_vectors,regression


def fit(out,root,w,fitting,selection,arms,emit):
    x,y,text=fitting
    xv,yv,textv=selection
    assert x.shape==(512,D) and xv.shape==(256,D)
    assert w.shape==(K,D) and w.dtype==x.dtype==xv.dtype==t.float
    records={arm:[] for arm in arms if arm!='base'}
    best={}
    begin=time.monotonic()

    def submit(arm,k,payload,training,history=None):
        start=time.monotonic()
        if arm=='tfidf':
            f=ctrl.load_text(payload)
            tr,va=f(text),f(textv)
        elif payload[:4]==b'BF01':
            mat=t.where(expanded(root,payload),-w,w)
            tr,va=capped(x@mat.T),capped(xv@mat.T)
        else:
            f,_=ctrl.load_model(root,payload,w)
            tr,va=f(x),f(xv)
        if not t.isfinite(tr).all() or not t.isfinite(va).all():
            raise ArithmeticError(arm)
        correct=(va.argmax(1)==yv).sum().item()
        elapsed=time.monotonic()-start
        rec=dict(config=k,fit=(tr.argmax(1)==y).sum().item(),select=correct,
                 sha256=hashlib.sha256(payload).hexdigest(),bytes=len(payload),
                 preparation_s=training,selection_s=elapsed)
        if history is not None:
            rec['train_history']=history
        if elapsed+training>300 or len(records[arm])>=4:
            raise RuntimeError('budget exceeded')
        if arm not in best or best[arm]['select']<correct:
            best[arm]=rec
            (out/(arm+'.bin')).write_bytes(payload)
        records[arm].append(rec)
        emit('candidate',arm=arm,option=k,nbytes=len(payload),fit=rec['fit'],
             selection=correct,seconds=elapsed+training)

    for j,lam in enumerate(LAM):
        before=time.monotonic()
        center,d=train_vectors(x,y,lam)
        vector_time=time.monotonic()-before
        for name,groups,adj in [('BF01',D,True),('tied512',56,True),('tied2048',248,True),
                                ('uncentered_sign',D,False),('binary',D,True),('ridge',D,True)]:
            now=time.monotonic()
            if name=='ridge':
                payload=ctrl.encode_classifier(root,d,-d@center)
            elif name=='binary':
                flips=sign_bits(t.ones_like(w),center,d)
                payload=ctrl.encode_classifier(root,1-2*flips.float())
            else:
                payload=pack(root,sign_bits(w,center,d,groups,adj))
            submit(name,j,payload,vector_time+time.monotonic()-now)
        now=time.monotonic()
        payload=ctrl.encode_examples(root,x,y,(0,1,4,8)[j])
        submit('nearest',j,payload,time.monotonic()-now)
        now=time.monotonic()
        payload=ctrl.text_model(text,y,(1,3,8,32)[j])
        submit('tfidf',j,payload,time.monotonic()-now)
        # Each setting gets one evaluation on the same 256 selection examples.
        now=time.monotonic()
        init=regression(x,y,w,lam)
        reg=time.monotonic()-now
        for rank in RANKS:
            if rank!=15:
                now=time.monotonic()
                payload=ctrl.encode_factors(root,init[0][:rank],init[1][:,:rank],32)
                submit('rr'+str(rank),j,payload,reg+time.monotonic()-now)
            for method in (('warm',) if rank==15 else ('warm','adam')):
                now=time.monotonic()
                warm=method=='warm'
                a,b,trace=optimize(x,y,w,rank,RATES[j],init if warm else None)
                cost=time.monotonic()-now+(reg if warm else 0.)
                if rank!=15:
                    now=time.monotonic()
                    payload=ctrl.encode_factors(root,a,b,32)
                    submit(method+str(rank),j,payload,cost+time.monotonic()-now,trace)
                if warm and rank in (4,8,15):
                    name,bits={4:('half4',16),8:('byte8',8),15:('four15',4)}[rank]
                    now=time.monotonic()
                    payload=ctrl.encode_factors(root,a,b,bits)
                    submit(name,j,payload,cost+time.monotonic()-now,trace)

    for arm,choices in records.items():
        if len(choices)!=4 or best[arm]!=max(choices,key=lambda z:z['select']):
            raise RuntimeError('selection count or order')
        assert hashlib.sha256((out/(arm+'.bin')).read_bytes()).hexdigest()==best[arm]['sha256']
    lock={'chosen':{a:b['config'] for a,b in best.items()},'records':records,
          'total_seconds':time.monotonic()-begin,'base_head':root}
    p=out/'locked.json'
    with p.open('x') as f:
        json.dump(lock,f,indent=1,sort_keys=True,allow_nan=False)
        f.write('\n')
    emit('locked',sha256=hashlib.sha256(p.read_bytes()).hexdigest(),seconds=lock['total_seconds'])
    return lock
