"""Folded lattice readout vs the very same external code geometry on public development data."""
import json
import time
from pathlib import Path

import numpy as np
import torch as t

from bitcode import digest_tensor
from bench import loaded,write,time_single,unrestricted,other
from extract import ready,extract
from learn import capped,LAM
from panel import digest,load
from foldcode import K,D,IDS,BANK,STEP,SHIFT,decode,encode,fold,digest as selected_digest
from finite_fit import solve
from live import Live


def shifted(head,rows):
    # Only call on the clean starting head. No dense folded weights survive fitting.
    return fold(head[list(rows)].view(t.uint16).numpy())


def as_scores(h,codes,z):
    w=(BANK[codes].reshape(K,D)*STEP+z).astype('f4')*(2.**(-SHIFT))
    return capped(h@t.from_numpy(w).T)


def fitting(head,root,fit,xv,yv,out,emit,ids=IDS):
    x,y=fit
    work=shifted(head,ids)
    report={}
    for name,origin in [('fit',work),('uncorrected',np.zeros_like(work))]:
        stats=[]
        for j,lam in enumerate(LAM):
            start=time.monotonic()
            u,log=solve(x.numpy(),y.numpy(),origin,lam)
            packet=encode(root,u)
            tr=as_scores(x,u,origin)
            va=as_scores(xv,u,origin)
            elapsed=time.monotonic()-start
            if elapsed>300:
                raise RuntimeError('setting time cap')
            score=int((va.argmax(1)==yv).sum())
            if not stats or score>max(item['select'] for item in stats):
                (out/(name+'.bin')).write_bytes(packet)
            stats.append(dict(option=j,training=int((tr.argmax(1)==y).sum()),select=score,
                              packet=digest(packet),total_s=elapsed,**log))
            emit('setting',family=name,**stats[-1])
        winner=max(stats,key=lambda q:q['select'])
        report[name]=dict(choices=stats,selected=winner['option'],sha256=winner['packet'])
    write(report,out/'frozen.json')
    emit('frozen',sha=digest((out/'frozen.json').read_bytes()))
    return report


def code_score(h,head,rows):
    weights=head.view(t.int16)[list(rows)].float()*(2.**(-SHIFT))
    return capped(h@weights.T)


def full_check(h,head,ids):
    # Retention is unrestricted. Only the first chunk contains active rows.
    out=[]
    for idx,chunk in enumerate(head.split(4096)):
        if idx==0:
            v=t.empty(chunk.shape,dtype=t.float32)
            keep=t.ones(len(chunk),dtype=t.bool)
            keep[list(ids)]=False
            v[keep]=chunk[keep].float()
            v[list(ids)]=chunk.view(t.int16)[list(ids)].float()*(2.**(-SHIFT))
        else:
            v=chunk.float()
        out.append(capped(h@v.T))
    return other(t.cat(out,1))


def runtime(head,root,packets,h,ret,emit,ids=IDS):
    marker=time.monotonic()
    base=other(unrestricted(ret,head))
    live=Live(head.view(t.uint16).numpy(),root,packets,ids)
    negative=live.negative()
    emit('site',base=base,pins=live.pins,ref_ns=live.ref_ns,rejected_at=negative)
    # Compare to the externally decoded computation on the same weights.
    work=shifted(head,ids)
    equivalent={name:as_scores(h,decode(root,p),work) for name,p in packets.items()}
    del work
    predictions={}
    report={}
    def measure(name,readout,setup):
        start=time.perf_counter_ns()
        result=readout(h)
        ns=time.perf_counter_ns()-start
        single_ns,single=time_single(readout,h)
        if not t.isfinite(result).all():
            raise ArithmeticError(name)
        ids_out=result.argmax(1).tolist()
        predictions[name]=ids_out
        report[name]=dict(batch_ns=ns,single_ns=single_ns,prepare_ns=setup,
                          sha=digest_tensor(result),predict=digest(bytes(ids_out)),
                          single_changes=sum(a!=b for a,b in zip(ids_out,single,strict=True)))
        if name in equivalent and not t.equal(result,equivalent[name]):
            raise AssertionError('external and in-place predictions diverge')

    start=time.perf_counter_ns()
    u=decode(root,packets['uncorrected'])
    ext=t.from_numpy(BANK[u].reshape(K,D).copy().astype('i1'))
    setup=time.perf_counter_ns()-start
    # Same positive scale. No original word is needed to make these predictions.
    measure('external',lambda features:capped(features@(ext.float()/16.).T),setup)
    report['external']['expanded_bytes']=ext.nbytes
    del ext
    for name in ['fit','uncorrected']:
        change=live.move(name)
        measure(name,lambda features:code_score(features,head,ids),change['total_ns'])
        probe=full_check(ret,head,ids)
        report[name]['restore']=live.move('base')
        probe['changed']=sum(a!=b for a,b in zip(probe['tokens'],base['tokens'],strict=True))
        report[name].update(install=change,retention=probe)
    emit('checks',elapsed_s=time.monotonic()-marker,measurements=report)
    return live,predictions,report,base


def execute():
    t.set_grad_enabled(False)
    t.manual_seed(485)
    begin=time.monotonic()
    tables,panel=load('corpus')
    assert panel==loaded('panel.json')
    m,tok,Paths,emit,entire=ready()
    def hidden(part,repeat=False):
        return extract(m,tok,Paths,tables,panel,part,emit,repeat)
    def labels(part):
        return t.tensor([q[1] for q in panel[part]])
    head=m.d['lm_head.weight']
    root=selected_digest(head.view(t.uint16).numpy(),IDS)
    if root!=loaded('initial.json')['initial']:
        raise ValueError('wrong calibration')
    out=Path('runs')
    out.mkdir()
    record=fitting(head,root,(hidden('fit'),labels('fit')),hidden('select'),labels('select'),out,emit)
    packets={key:(out/(key+'.bin')).read_bytes() for key in record}
    if not all(digest(p)==record[k]['sha256'] for k,p in packets.items()):
        raise ValueError('selected arm mismatch')
    if digest_tensor(head)!=entire:
        raise AssertionError('fitting altered model')
    ret=hidden('retain')
    h=hidden('assess')
    live,pred,report,base=runtime(head,root,packets,h,ret,emit)
    write(live.hundred(),out/'transitions.json')
    assert live.active=='base' and digest_tensor(head)==entire
    install=live.move('fit')
    start=time.monotonic()
    again=hidden('assess',True)
    scores=code_score(again,head,IDS)
    elapsed=time.monotonic()-start
    restore=live.move('base')
    if not t.equal(again,h) or digest_tensor(scores)!=report['fit']['sha']:
        raise AssertionError('different live outcome')
    ret2=hidden('retain',True)
    if not t.equal(ret,ret2) or base!=other(unrestricted(ret2,head)) or digest_tensor(head)!=entire:
        raise AssertionError('unclean restoration')
    with (out/'predictions.jsonl').open('x') as f:
        for k in ('fit','uncorrected','external'):
            arm={'fit':'FQ01','uncorrected':'FQ_raw','external':'E8'}[k]
            print(json.dumps(dict(arm=arm,indices=[s[0] for s in panel['assess']],
                                  predicted=pred[k]),separators=(',',':')),file=f)
    emit('final',sha=entire,logits=digest_tensor(scores),retention=base['sha'],
         added=install,inverse=restore,cold_s=elapsed,total_s=time.monotonic()-begin)


if __name__=='__main__':
    execute()
