"""Collect exact-prefix features from the existing packed CPU model."""
from pathlib import Path
import json
import time

import torch as t

from bitcode import IDS,digest_tensor
from layout_head import batches,messages
from panel import CODES,TOKENIZER,digest


def ready():
    from run import Model,root,tokenizer,Paths,emit
    assert digest((root/'tokenizer.json').read_bytes())==TOKENIZER
    assert [tokenizer.encode(c).ids for c in CODES]==[[i] for i in IDS]
    now=time.monotonic()
    m=Model(root)
    m.active=[]
    head=m.d['lm_head.weight']
    assert head.shape==(200058,2304) and head.dtype==t.bfloat16
    stamp=time.monotonic()
    pin=digest_tensor(head)
    emit('loaded',checkpoint_read_s=stamp-now,pin_s=time.monotonic()-stamp,root=pin,
         mapped=m.mapped,base_bytes=head.nbytes,torch=t.__version__,threads=t.get_num_threads())
    return m,tokenizer,Paths,emit,pin


def hidden(m,paths):
    m.dist=paths.dist
    m.conv=paths.conv
    m.active=[]
    return m.hidden(paths.ids)[paths.ends].contiguous()


def extract(model,tokenizer,Paths,tables,panel,part,emit,repeat=False):
    before=time.monotonic()
    plan=json.loads(Path('layout.json').read_text())[part]
    values=[]
    seq=messages(tables,panel,part)
    for j,((batch,n),layout) in enumerate(zip(batches(seq,tokenizer),plan,strict=True)):
        tick=time.monotonic()
        p=Paths(batch)
        if n!=len(p.ids) or layout['nodes']!=n or digest(json.dumps(batch))!=layout['sha256']:
            raise RuntimeError('path layout changed')
        v=hidden(model,p)
        if not t.isfinite(v).all() or v.dtype!=t.float:
            raise ArithmeticError('invalid features')
        emit('packed',part=part,repeat=repeat,block=j,n=len(batch),nodes=n,sha=digest_tensor(v),
             seconds=time.monotonic()-tick)
        values.append(v)
    x=t.cat(values)
    emit('features',part=part,repeat=repeat,n=len(x),sha=digest_tensor(x),
         seconds=time.monotonic()-before,bytes=x.nbytes)
    return x


def parity(m,tokenizer,Paths,tables,panel,reference,emit):
    import model
    rows=messages(tables,panel,'fit')[:3]
    for i,row in enumerate(rows):
        p=Paths([tokenizer.encode(row).ids])
        m.dist=p.dist
        m.conv=model.conv
        m.active=[]
        h=m.hidden(p.ids)[p.ends]
        score=m.d['lm_head.weight'][IDS].float().T
        a,b=h@score,reference[i:i+1]@score
        gap=float((a-b).abs().max())
        emit('packing_check',row=i,max_logit_gap=gap,matched=bool(a.argmax()==b.argmax()))
        if gap>.10 or not a.argmax()==b.argmax():
            raise RuntimeError('prefix parity')
