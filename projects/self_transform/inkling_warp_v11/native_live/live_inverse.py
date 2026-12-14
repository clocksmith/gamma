"""Inverse operating on the installed projections only, in an independent process."""
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path
import hashlib,json,sys,time,resource
import numpy as np
import joint as j
import storage as st

def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)

def length(sites):
    return sum(2*int(np.prod(j.shape(i))) for i in sites)

def regions(segment,sites):
    j.require(length(sites)==segment.size and list(sites)==sorted(set(sites)) and sites,'layout')
    offset=0
    for i in sites:
        view=np.ndarray(j.shape(i),dtype='<u2',buffer=segment.buf,offset=offset)
        yield i,view
        offset+=view.nbytes

def unpack(w,i,config):
    s=st.validate(w,i)
    n=len(w)//j.core.CHUNK
    key=None
    stream=bytearray()
    stripes=[]
    for t,sl in enumerate(j.core.tiles(len(w))):
        frame,b,part=j.extract(w[sl],i,t,n,config,j.factor_size(s))
        if key is None:key=frame
        j.require(key==frame,'frame disagreement')
        stream.extend(b)
        stripes.append(part)
    arm,k,size,code=key
    j.require(size==len(stream),'short body')
    raw=j.expand(stream,k,j.factor_size(s))
    j.require(j.digest(raw)==code,'factor identity')
    return arm,raw,stripes

def inverse(w,raw,parts,commit):
    h=hashlib.sha256()
    ab=j.materialize(raw,w.shape)
    for sl,(wanted,n,stream) in zip(j.core.tiles(len(w)),parts,strict=True):
        _,lo,m,_=j.intervals(w[sl],j.core.change(ab,sl),True)
        v=j.unrank(lo,m,n,stream)
        j.require(j.digest(v)==wanted,'starting strip')
        h.update(v)
        if commit:w[sl]=v
    return h.hexdigest()

def recover(segment,sites,config):
    start=time.perf_counter()
    checks=[]
    inputs=[]
    arm=None
    n=0
    for i,w in regions(segment,sites):
        before=j.digest(w).hex()
        k,raw,parts=unpack(w,i,config)
        if arm is None:arm=k
        j.require(arm==k,'mixed methods')
        expected=inverse(w,raw,parts,False)
        checks.append(dict(site=i,entry=before,exit=expected,adapter=j.digest(raw).hex()))
        inputs.append((raw,parts))
        n+=sum(32+len(b) for _,_,b in parts)
    # All expected values are from the active bytes. No hash oracle or factor input.
    for (_,w),q in zip(regions(segment,sites),checks,strict=True):
        j.require(j.digest(w).hex()==q['entry'],'change in preflight')
    t1=time.perf_counter()
    for (_,w),q,(raw,parts) in zip(regions(segment,sites),checks,inputs,strict=True):
        j.require(inverse(w,raw,parts,True)==q['exit'],'change during commit')
    t2=time.perf_counter()
    for (_,w),q in zip(regions(segment,sites),checks,strict=True):
        j.require(j.digest(w).hex()==q['exit'],'committed bytes')
    elapsed=time.perf_counter()
    return dict(method=arm,sites=checks,preflight_s=t1-start,commit_s=t2-t1,check_s=elapsed-t2,
                seconds=elapsed-start,strip_bytes=n,returned=sum(len(q) for q,_ in inputs),
                rss=rss()),[q for q,_ in inputs]

def main(name,spec,pin):
    sites=list(map(int,spec.split(',')))
    conf=st.configuration('learned/generators.bin',pin)
    seg=SharedMemory(name=name,track=False)
    try:
        report,exports=recover(seg,sites,conf)
        pipe=sys.stdout.buffer
        pipe.write(json.dumps(report,sort_keys=True,separators=(',',':')).encode('ascii')+b'\n')
        for item in exports:pipe.write(item)
        pipe.flush()
    finally:seg.close()

if __name__=='__main__':main(*sys.argv[1:])
