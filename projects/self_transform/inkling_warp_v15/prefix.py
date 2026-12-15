"""Can the entire cached state be reused under a new choice of routing biases?"""
import copy
from hashlib import sha256
import json
import platform
import resource
import sys
from time import perf_counter

import numpy as np
import torch as t
from mask import HERE, check, sha, emit, runtime, attach, Resident, rows
from live import BASE
from common import raw
from mediation import routing, TRACE
from protection import Capture, BIAS, digest
from witness import challenge, corner
from witness_controls import timed, fit, probes, replay, fixtures

LIB=HERE/'receipts/bias01'


def pin(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).digest()


def fingerprint(h):
    """All persistent tensors and scalar counters, including zero padding."""
    h.verify()
    check(h.tree is h.paths is h.select is None,'cache state')
    fields=['n','limit','k','c','length','grid','rows']
    fields+=['live','pos','current','distance'] if hasattr(h,'live') else []
    check(set(vars(h))==set(fields)|{'kv','history','select','tree','paths'},'new fields')
    d=sha256()
    def put(k,x):
        if isinstance(x,t.Tensor):
            check(x.is_contiguous(),'cache layout')
            d.update(pin((k,str(x.dtype),list(x.shape))))
            d.update(raw(x))
        else:
            d.update(pin((k,x)))
    for k in fields:
        put(k,getattr(h,k))
    for label,bank in [('kv',h.kv),('conv',h.history)]:
        for k in sorted(bank):
            put((label,k),bank[k])
    return d.hexdigest()


class Switch:
    """One trusted, single-writer evaluation. The mask is always relative to base."""
    def __init__(self,session):
        self.weights=[w[BIAS] for w in session.model.layers]
        check(len(self.weights)==24 and all(w.dtype==t.float32 and w.is_contiguous()
              and w.shape==(128,) for w in self.weights),'layout')
        self.root=self.now=digest(self.weights)
        self.bits=np.zeros((24,128),dtype='uint32')

    def prepare(self,goal):
        check(digest(self.weights)==self.now,'stale')
        check(goal.shape==(24,128) and goal.dtype==np.uint32,'packet')
        tmp=np.stack([x.numpy() for x in self.weights])
        tmp.view('uint32')[:]^=self.bits^goal
        check(np.abs(tmp).max()<=2,'range')
        return tmp

    def move(self,goal):
        start=perf_counter()
        expected=sha(self.prepare(goal).tobytes())
        update=t.from_numpy((self.bits^goal).view('int32'))
        complete=0
        try:
            for w,x in zip(self.weights,update,strict=True):
                w.view(t.int32).bitwise_xor_(x)
                complete+=1
            check(digest(self.weights)==expected,'destination')
        except BaseException:
            for i in reversed(range(complete)):
                self.weights[i].view(t.int32).bitwise_xor_(update[i])
            check(digest(self.weights)==self.now,'rollback')
            raise
        self.bits,self.now=goal,expected
        return perf_counter()-start


def clone(history):
    h=copy.copy(history)
    h.kv={k:v.clone() for k,v in history.kv.items()}
    h.history={k:v.clone() for k,v in history.history.items()}
    h.length=history.length.clone()
    return h


def advance(s,h,token):
    s.serve.set([],True)
    try:
        s.model.history=h
        s.model.conv=h.conv
        begin=perf_counter()
        z=s.serve.advance([0],[token])
        seconds=perf_counter()-begin
        return dict(state=fingerprint(h),logits=sha(raw(z)),top=int(z.argmax()),seconds=seconds)
    finally:
        s.serve.clear()


def fresh(s,ids):
    path=Capture()
    with routing(s,path):
        s.serve.set([],True)
        try:
            start=perf_counter()
            z,n=s.serve.prefill([ids],2)
            prefill=perf_counter()-start
            h=s.model.history
            token=int(z.argmax())
            start=perf_counter()
            state=fingerprint(h)
            logits=sha(raw(z))
            check(n==len(ids) and len(path.route)==48,'coverage')
            copied=h.length.nbytes+sum(v.nbytes for bank in (h.kv,h.history) for v in bank.values())
            row=dict(state=state,logits=logits,top=token,bytes=h.bytes(),copied=copied,route=path.fingerprint(),
                     prefill=prefill,hash_seconds=perf_counter()-start)
            return path,h,row
        finally:
            s.serve.clear()


def suite(base):
    return probes(base,(LIB/'chosen.rb').read_bytes(),(LIB/'all.rb').read_bytes(),
                  json.loads((LIB/'packing.json').read_text()))


def compare(s,sw,ids,label,contract):
    path,original,src=fresh(s,ids)
    check(sw.now==sw.root,'origin')
    xs=path.by_layer(path.activation)
    ys=path.by_layer(path.route)
    del path
    key=pin((contract,sw.root,ids,src['state'],src['route'],src['logits'],2))
    proof,margins,stats=fit(xs,ys,sw.prepare(sw.bits),key)
    emit(event='capture',case=label,tokens=len(ids),binding=key.hex(),base=src,**stats)
    # The checker is local to this snapshot. Reference arrays, the control
    # table and a second cache exist only for these head-to-head checks.
    programs=suite(sw.prepare(sw.bits))
    times=[]
    try:
        for name,delta in programs.items():
            target=sw.prepare(delta)
            ok,tc=timed(proof.ok,target)
            safe,tm=timed(margins.ok,target,delta!=0)
            same,tr=timed(replay,xs,ys,target)
            check(same==ok and (ok or not safe),'unsafe or incomplete decision')
            del target
            install=sw.move(delta)
            # Compute the unchecked delayed answer even on rejected edits.
            # Never reuse the reference cache object after a write to the branch.
            fp,identity=timed(fingerprint,original)
            check(fp==src['state'],'cache changed')
            branch,tcop=timed(clone,original)
            delayed=advance(s,branch,src['top'])
            del branch
            actual,h,row=fresh(s,ids)
            exact=actual.fingerprint()==src['route']
            check(exact==ok,'native ordered routes')
            immediate=advance(s,h,src['top'])
            del actual,h
            matches=[row[k]==src[k] for k in ('state','logits','top')]
            continuation=[delayed[k]==immediate[k] for k in ('state','logits','top')]
            check(not ok or all(matches+continuation),'unsafe reuse')
            emit(event='branch',case=label,arm=name,target=sw.now,changed=int(np.count_nonzero(delta)),
                 accept=ok,margin=safe,scores=same,fresh=row,delayed=delayed,step=immediate,
                 prefix_matches=matches,next_matches=continuation,install=install,
                 witness_s=tc,margin_s=tm,score_s=tr,copy_s=tcop,identity_s=identity)
            times.append((name,sw.now))
    finally:
        undo=sw.move(programs['base'])
        check(sw.now==sw.root and fingerprint(original)==src['state'],'final cache')
    # BC after removing A must equal a new direct BC installation.
    try:
        sw.move(programs['BC'])
        check(sw.now==dict(times)['BC'],'peel')
    finally:
        sw.move(programs['base'])
        check(sw.now==sw.root,'BC undo')
    emit(event='closed',case=label,count=len(times),undo=undo,bias=sw.now,peel=dict(times)['BC'])


def main():
    runtime('st15_prefix','retain_16,dev-prompts.json')
    tok=attach()
    development=rows(tok,'dev')
    contract=pin((BASE,sha((HERE/'PREFIX.sha256').read_bytes()),TRACE,platform.machine(),
                  t.__version__,t.get_num_threads(),np.__version__,sys.byteorder))
    emit(event='fixtures',binding=contract.hex(),small=challenge(),controls=fixtures(),edge=corner())
    if '--check' in sys.argv:
        return
    s=Resident(tok)
    sw=Switch(s)
    panels=[('facts',[q[2] for q in s.keep]),('other',[q['ids'] for q in development])]
    start=perf_counter()
    for tag,sequences in panels:
        check(len(sequences)==16,'inputs')
        for i,ids in enumerate(sorted(sequences,key=pin)[:8]):
            compare(s,sw,ids,tag+str(i),contract)
            check(perf_counter()-start<75*60 and
                  resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20,'study limit')
        s.verify(tag,full=True)
    emit(event='complete',count=256,seconds=perf_counter()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main()
