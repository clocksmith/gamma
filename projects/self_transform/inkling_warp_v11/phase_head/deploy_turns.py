"""PT01. One real Inkling model, ordinary BF16 scores. No archived predictions are loaded."""
import gc
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch as t
from bitcode import digest_tensor
from bench import loaded,write,time_single,unrestricted,other
from extract import ready,extract
from learn import capped
from panel import IDS,load
from shell import Orbit,need,fp
from turns import NATIVE,EXTRA,ARMS,pack,unpack,states_of,external,encode,sha,perms
from train_turns import fit,PENALTIES
from actor import Actor,rows_hash
from witness import witness


def current(words,ids):
    return words[list(ids)]


def native_logits(h,head,ids):
    return capped(h@head[list(ids)].float().T)


def external_logits(h,w):
    return capped(h@t.from_numpy(w).T)


def weights(o,states,name,cmd):
    if name in NATIVE:
        w=encode(o,states,cmd,name)
        return fp(w),sha(w)
    w=external(cmd,name)
    return w,sha(w)


def train_all(head,ids,root,x,y,xv,v,o,out,emit):
    start=time.monotonic()
    words=head.view(t.uint16).numpy()
    s=states_of(current(words,ids))
    emit('training_states',seconds=time.monotonic()-start,bytes=s.nbytes,sha=sha(s))
    choices={}
    for name in ARMS:
        reports=[]
        for i,lam in enumerate(PENALTIES):
            now=time.monotonic()
            cmd,stats=fit(x.numpy(),y.numpy(),s,name,o,lam)
            wire=pack(root,ids,name,cmd)
            check=unpack(root,ids,name,wire)
            need(np.array_equal(check,cmd))
            w,active=weights(o,s,name,check)
            scores=external_logits(x,w)
            val=external_logits(xv,w)
            need(t.isfinite(val).all() and t.isfinite(scores).all())
            n=int((scores.argmax(1)==y).sum())
            sel=int((val.argmax(1)==v).sum())
            seconds=time.monotonic()-now
            need(seconds<300,'fit time cap')
            if not reports or sel>max(k['selected'] for k in reports):
                (out/(name+'.bin')).write_bytes(wire)
            entry=dict(option=i,training=n,selected=sel,packet=sha(wire),nbytes=len(wire),
                       matrix=active,seconds=seconds,**stats)
            reports.append(entry)
            emit('setting',name=name,**entry)
        pick=max(reports,key=lambda q:q['selected'])
        choices[name]=dict(history=reports,chosen=pick['option'],selected=pick['selected'],
                           matrix=pick['matrix'],packet=pick['packet'])
    main=max(('phase','triple'),key=lambda name:choices[name]['selected'])
    frozen=dict(root=root,ids=ids,main=main,choices=choices,seconds=time.monotonic()-start)
    write(frozen,out/'frozen.json')
    emit('frozen',main=main,sha=sha((out/'frozen.json').read_bytes()))
    return frozen


def packet(out,name,stamp):
    data=(out/(name+'.bin')).read_bytes()
    need(sha(data)==stamp,'changed deployment')
    return data


def change(head,o,out,frozen,name,install):
    start=time.perf_counter_ns()
    sel=frozen['choices'][name]
    wire=packet(out,name,sel['packet']) if install else None
    words=head.view(t.uint16).numpy()
    # No actor or wire persists from a preceding deployment. Undo only reads
    # installed words. Integrity hashes in the harness never generate data.
    actor=Actor(words,frozen['ids'],o,active=None if install else name)
    recovered,r=actor.run(name,frozen['root'],sel['packet'],sel['matrix'],wire)
    need((recovered is None if install else sha(recovered)==sel['packet']))
    r['with_load_ns']=time.perf_counter_ns()-start
    return r


def stress(head,o,out,frozen):
    words=head.view(t.uint16).numpy()
    ids=frozen['ids'];root=frozen['root']
    name=frozen['main']
    wire=packet(out,name,frozen['choices'][name]['packet'])
    damaged=wire[:-1]+bytes([wire[-1]^1])
    try:
        Actor(words,ids,o).run(name,root,sha(wire),frozen['choices'][name]['matrix'],damaged)
    except ValueError:
        need(rows_hash(words,ids)==root)
    else:
        raise RuntimeError('corrupt packet accepted')
    del damaged,wire
    steps=[]
    for j in range(10):
        for arm in NATIVE[j%5:]+NATIVE[:j%5]:
            steps.append(change(head,o,out,frozen,arm,True))
            steps.append(change(head,o,out,frozen,arm,False))
    write(steps,out/'transitions.json')
    return dict(rejection=root,path=sha((out/'transitions.json').read_bytes()),steps=len(steps))


def prepare_external(head,o,out,frozen,name,h):
    ids=frozen['ids']
    sel=frozen['choices'][name]
    data=packet(out,name,sel['packet'])
    cmd=unpack(frozen['root'],ids,name,data)
    s=states_of(current(head.view(t.uint16).numpy(),ids)) if name in NATIVE else None
    w,active=weights(o,s,name,cmd)
    need(active==sel['matrix'])
    if name in NATIVE:
        # Only the scores survive this scope. This is a direct external scorer.
        return external_logits(h,w)
    return w


def sparse_equivalent(head,ids,mask,h):
    # A sparse table discarding the tiny coordinates retains the high coordinates
    # exactly. If accumulation sees the discarded terms, log that difference.
    a=head[list(ids)].float()
    keep=a.abs()>=2.**-9
    need(int(keep.sum())==3*len(ids)*288)
    q=a.masked_fill(~keep,0.)
    scores=capped(h@q.T)
    return dict(logit_sha=digest_tensor(scores),exact=bool(t.equal(scores,mask)),
                delta=float((scores-mask).abs().max()),disagreements=int((scores.argmax(1)!=mask.argmax(1)).sum()))


def serve(head,h,retain,frozen,o,out,emit):
    ids=frozen['ids']
    base=other(unrestricted(retain,head))
    results={}
    predictions={}
    for name in ARMS:
        start=time.perf_counter_ns()
        value=prepare_external(head,o,out,frozen,name,h)
        setup=time.perf_counter_ns()-start
        result=dict(external_prepare_ns=setup)
        if name in NATIVE:
            result['install']=change(head,o,out,frozen,name,True)
            read=lambda x:native_logits(x,head,ids)
        else:
            read=lambda x:external_logits(x,value)
        now=time.perf_counter_ns()
        scores=read(h)
        batch=time.perf_counter_ns()-now
        need(t.isfinite(scores).all())
        serial,labels=time_single(read,h)
        pred=scores.argmax(1).tolist()
        result.update(batch_ns=batch,serial_ns=serial,sha=digest_tensor(scores),
                      single_changes=sum(a!=b for a,b in zip(pred,labels,strict=True)),
                      prediction_sha=sha(bytes(pred)))
        predictions[name]=pred
        if name in NATIVE:
            need(t.equal(scores,value),'external copy mismatch')
            del value
            result['external_sha']=result['sha']
            if name=='triple':
                result['table']=sparse_equivalent(head,ids,scores,h)
            now=time.monotonic()
            cert=witness(head.view(t.uint16).numpy(),ids,name,o.pref)
            sel=frozen['choices'][name]
            need(cert['root']==frozen['root'] and cert['program']==sel['packet'],'scalar inverse')
            result['independent']=dict(seconds=time.monotonic()-now,**cert)
            controls=other(unrestricted(retain,head))
            result['base_changes']=sum(a!=b for a,b in zip(controls['tokens'],base['tokens'],strict=True))
            result['retention']=controls
            result['undo']=change(head,o,out,frozen,name,False)
        results[name]=result
        emit('served',name=name,**result)
    return predictions,results,base


def full(head,frozen,h,retain,hidden,whole,indices,o,out,emit,begin):
    pred,tag,base=serve(head,h,retain,frozen,o,out,emit)
    emit('checks',first=base,**stress(head,o,out,frozen))
    need(digest_tensor(head)==whole,'switch check')
    name=frozen['main']
    installed=change(head,o,out,frozen,name,True)
    now=time.monotonic()
    replay=hidden('assess',True)
    logits=native_logits(replay,head,frozen['ids'])
    elapsed=time.monotonic()-now
    need(digest_tensor(logits)==tag[name]['sha'] and t.equal(replay,h))
    undo=change(head,o,out,frozen,name,False)
    final_tokens=hidden('retain',True)
    need(t.equal(final_tokens,retain))
    base2=other(unrestricted(final_tokens,head))
    post=digest_tensor(head)
    need(base2==base and post==whole,'whole head restore')
    with (out/'predictions.jsonl').open('x') as f:
        for name in ARMS:
            print(json.dumps(dict(arm=name,indices=indices,predicted=pred[name]),separators=(',',':')),file=f)
    emit('final',sha=post,seconds=time.monotonic()-begin,main=name,apply=installed,rollback=undo,
         replay_s=elapsed,logits=digest_tensor(logits),retention_sha=base2['sha'])


def setup_geometry(emit):
    now=time.monotonic()
    p=loaded('boundary.json')
    o=Orbit(22,cutoff=(int(p['rad2']),bytes.fromhex(p['table'])))
    m,s=perms()
    emit('orbit',seconds=time.monotonic()-now,cut_bytes=o.packed.nbytes,
         expanded_prefix=o.pref.nbytes,permutation=m.nbytes,sign=s.nbytes)
    return o


def main():
    t.set_grad_enabled(False)
    t.manual_seed(485)
    start=time.monotonic()
    tables,panel=load('corpus')
    need(panel==loaded('panel.json'))
    m,tok,Paths,emit,whole=ready()
    o=setup_geometry(emit)
    head=m.d['lm_head.weight']
    root=rows_hash(head.view(t.uint16).numpy(),IDS)
    need(root==loaded('initial.json')['initial'])
    out=Path('runs')
    out.mkdir()
    def hidden(part,repeat=False):
        return extract(m,tok,Paths,tables,panel,part,emit,repeat)
    def labels(part):
        return t.tensor([q[1] for q in panel[part]])
    frozen=train_all(head,IDS,root,hidden('fit'),labels('fit'),hidden('select'),labels('select'),o,out,emit)
    gc.collect()
    need(digest_tensor(head)==whole,'weight change during fit')
    ret=hidden('retain')
    h=hidden('assess')
    full(head,frozen,h,ret,hidden,whole,[q[0] for q in panel['assess']],o,out,emit,start)


if __name__=='__main__':
    main()
