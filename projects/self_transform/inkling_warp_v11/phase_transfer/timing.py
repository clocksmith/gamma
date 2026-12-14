"""Timing and state controls. FP32 and active BF16 scoring are separate from switching."""
import ctypes as C
from functools import lru_cache
import os
from statistics import median
import time

import numpy as np
import torch as t
from actor import rows_hash
from shell import need
from turns import sha
import alternatives as alt
import comparisons as other
import deploy_turns as pt
from bitcode import digest_tensor
from learn import capped
from bench import write,other as probe,unrestricted,time_single

K=56
D=2304
FAMILIES=('native','inside','outside')


@lru_cache(None)
def library():
    handle=C.CDLL(os.environ['DIRECT_LIB'])
    for name in FAMILIES:
        for width in [8,16]:
            fn=getattr(handle,name+str(width))
            fn.argtypes=[C.c_void_p,C.c_int,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p]
            fn.restype=None
    return handle


def runner(name,width,h,words,ids,external=None):
    need(name in FAMILIES and width in (8,16))
    indices=np.ascontiguousarray(ids,dtype='<u4')
    need(h.shape[1]==D and h.ndim==2 and h.is_contiguous() and h.device.type=='cpu' and h.dtype==t.float32)
    need(len(indices)==len(set(ids))==K and indices.max()<len(words) and words.shape[1]==D and
         words.dtype==np.uint16 and words.flags.c_contiguous and words.flags.aligned)
    need(alt.CENTERS.shape==(256,8) and alt.CENTERS.dtype==np.float32)
    if name=='outside':
        need(external is not None and external.shape==(K,288) and external.dtype==np.uint8 and
             external.flags.c_contiguous and int(external.max())<241)
    else:
        need(external is None)
    target=np.zeros(len(h),'u1')
    args=(h.data_ptr(),len(h),words.ctypes.data,indices.ctypes.data,alt.CENTERS.ctypes.data,
          None if external is None else external.ctypes.data,target.ctypes.data)
    owner=(h,words,indices,external)
    fn=getattr(library(),name+str(width))
    def run():
        _=owner
        start=time.perf_counter_ns()
        fn(*args)
        cost=time.perf_counter_ns()-start
        return cost,target
    return run


def readout_scores(name,mode,words,ids,h):
    if name=='native':
        return capped(h@t.from_numpy(words[list(ids)]).view(t.bfloat16).float().T)
    need(name in ('inside','outside') and mode=='e8')
    codes=words[list(ids)].view('u1')[:,alt.Y:alt.Y+288]
    return capped(h@t.from_numpy(alt.CENTERS[codes].reshape(K,D)).T)


def change(name,install,head,o,out,plan,chosen):
    if name=='native':
        return pt.change(head,o,out,plan,plan['main'],install)
    need(name=='inside')
    status=chosen['e8']
    tick=time.perf_counter_ns()
    wire=pt.packet(out,'e8',status['packet']) if install else None
    trans=alt.action(head.view(t.uint16).numpy(),plan['ids'],plan['root'],status['packet'],
                     'e8',status['deployed'],wire)
    trans['with_load_ns']=time.perf_counter_ns()-tick
    return trans


def loaded(name,h,head,ids,out,plan,chosen):
    w=head.view(t.uint16).numpy()
    if name=='outside':
        encoded=pt.packet(out,'e8',chosen['e8']['packet'])
        data=alt.commands(plan['root'],ids,'e8',encoded)
    else:
        data=None
    return {lane:runner(name,lane,h,w,ids,data) for lane in (8,16)}


def calibrate(h,head,o,out,plan,chosen):
    ids=plan['ids']
    x=h[:96].contiguous()
    records={}
    for name in FAMILIES:
        if name!='outside':
            mount=change(name,True,head,o,out,plan,chosen)
        kernels=loaded(name,x,head,ids,out,plan,chosen)
        times={b:[] for b in (8,16)}
        for call in kernels.values():
            call()
        for j in range(5):
            for mode in ([8,16] if j%2==0 else [16,8]):
                times[mode].append(kernels[mode]()[0])
        del kernels
        choice=min(times,key=lambda lane:median(times[lane]))
        records[name]=dict(lane=choice,ns=times)
        if name!='outside':
            records[name]['mount']=mount
            records[name]['unwind']=change(name,False,head,o,out,plan,chosen)
    write(records,out/'lanes.json')
    return records


def race(h,head,o,out,plan,chosen,lanes,labels):
    ids=plan['ids'];records=[]
    rng=np.random.default_rng(84256)
    leading=rng.permutation([True,False]*6+[True])
    for j,lead in enumerate(leading):
        order=['inside','native'] if lead else ['native','inside']
        order.insert(int(rng.integers(3)),'outside')
        for name in order:
            data=dict(round=j,method=name,lane=lanes[name]['lane'])
            if name!='outside':
                data['install']=change(name,True,head,o,out,plan,chosen)
            kernel=loaded(name,h,head,ids,out,plan,chosen)[data['lane']]
            kernel()
            elapsed,pred=kernel()
            expected=labels[plan['main'] if name=='native' else 'e8']
            data.update(ns=elapsed,pin=sha(pred),changes=int(np.count_nonzero(pred!=expected)))
            del kernel
            if name!='outside':
                data['undo']=change(name,False,head,o,out,plan,chosen)
            records.append(data)
    write(records,out/'race.json')
    return sha((out/'race.json').read_bytes())


def sign_run(head,ids,root,key,entry,wire,install):
    start=time.perf_counter_ns()
    words=head.view(t.uint16).numpy()
    need(rows_hash(words,ids)==(root if install else entry['deployed']))
    mask=other.flips_of(root,wire)
    target=entry['deployed'] if install else root
    need(sha(wire)==key and sha(words[list(ids)]^mask)==target)
    for j,idx in enumerate(ids):
        words[idx]^=mask[j]
    need(rows_hash(words,ids)==target)
    return dict(target=target,elapsed=time.perf_counter_ns()-start)


def controls(head,ids,root,h,ret,chosen,out,emit):
    words=head.view(t.uint16).numpy()
    all_preds={}
    for name in ['base',*other.ROSTER]:
        need(rows_hash(words,ids)==root)
        record={}
        tick=time.perf_counter_ns()
        if name=='base':
            read=lambda x:pt.native_logits(x,head,ids)
            active=0
        else:
            entry=chosen[name]
            key=entry['packet']
            wire=pt.packet(out,name,key)
            if name=='four':
                record['mount']=alt.action(words,ids,root,key,name,entry['deployed'],wire)
                del wire
                read=lambda x:pt.native_logits(x,head,ids)
                active=0
            elif name=='bf_sign':
                record['mount']=sign_run(head,ids,root,key,entry,wire,True)
                read=lambda x:pt.native_logits(x,head,ids)
                active=len(wire)
            else:
                read,active=other.scorer(name,root,wire,words[list(ids)],ids)
                del wire
        clock=time.perf_counter_ns()
        score=read(h)
        stop=time.perf_counter_ns()
        need(t.isfinite(score).all())
        cost,serial=time_single(read,h)
        del read
        pred=score.argmax(1).tolist()
        all_preds[name]=pred
        record.update(serial_ns=cost,batch_ns=stop-clock,prepare_ns=clock-tick,
                      logit_sha=digest_tensor(score),individual_changes=int(np.count_nonzero(np.array(pred)!=serial)),
                      predicted=sha(bytes(pred)),active_bytes=active)
        if name in other.WEIGHT:
            record['retention']=probe(unrestricted(ret,head))
            if name=='four':
                record['undo']=alt.action(words,ids,root,key,name,entry['deployed'])
            elif name=='bf_sign':
                record['undo']=sign_run(head,ids,root,key,entry,wire,False)
                del wire
        need(rows_hash(words,ids)==root)
        emit('external',name=name,**record)
    return all_preds
