"""Resident input arrays, all-site preflight and an isolated inverse."""
from contextlib import contextmanager
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path
import gc,hashlib,json,subprocess,sys,time
import numpy as np
import joint as j
import storage as st
import live_inverse as inv

@contextmanager
def resident(sites):
    seg=SharedMemory(create=True,size=inv.length(sites),track=True)
    try:yield seg
    finally:
        seg.unlink()
        seg.close()

def from_bytes(raw,s):
    j.require(len(raw)==j.factor_size(s),'length')
    n=32*s[1]
    buf=np.frombuffer(raw,'<u2')
    return buf[:n].reshape(32,s[1]).copy(),buf[n:].reshape(s[0],32).copy()

def verify(segment,sites,pins,field,params=None):
    h=hashlib.sha256(b'Inkling shared binary16 attention v1\x00')
    for (i,w),q in zip(inv.regions(segment,sites),pins,strict=True):
        j.require(i==q['site'] and list(w.shape)==q['shape'],'site')
        sig=j.digest(w)
        j.require(sig.hex()==q[field],'wrong '+field+' at '+str(i))
        if params is not None:j.require(j.digest(*params[i]).hex()==q['adapter'],'published arrays')
        h.update(bytes([i]))
        h.update(sig)
    return h.hexdigest()

def prepare_one(w,i,params,config,arm,pin,table,commit):
    ab=params[i]
    raw=j.factor_data(ab)
    sig=j.digest(raw)
    j.require(sig.hex()==pin['adapter'],'source mismatch')
    B,A=j.materialize(raw,w.shape)
    codec,data,sizes=j.compress(raw)
    actual,facts=st.step(w,(B,A),i,arm,codec,data,sig,config,commit,table,not commit)
    j.require(actual==pin[arm],'cross-machine bytes')
    if not commit:
        j.require(facts['ordinary']==pin['ordinary'] and facts['casts']==pin['casts'],'reference')
        return dict(active=actual,site=i,compressed=len(data),rank=facts['rank_bytes'],
                    header=facts['frame_bytes'],changes=facts['changes'])

def install(segment,sites,pins,params,config,table,arm):
    t=time.perf_counter()
    j.require(list(params)==list(sites) and arm in j.ARMS,'input')
    before=verify(segment,sites,pins,'base',params)
    tic=time.perf_counter()
    receipts=[]
    for (i,w),pin in zip(inv.regions(segment,sites),pins,strict=True):
        receipts.append(prepare_one(w,i,params,config,arm,pin,table,False))
    j.require(verify(segment,sites,pins,'base',params)==before,'preflight changed state')
    t1=time.perf_counter()
    for (i,w),pin in zip(inv.regions(segment,sites),pins,strict=True):
        prepare_one(w,i,params,config,arm,pin,table,True)
    t2=time.perf_counter()
    active=verify(segment,sites,pins,arm,params)
    for pair in params.values():
        for arr in pair:arr.fill(0)
    params.clear()
    gc.collect()
    t3=time.perf_counter()
    return dict(base=before,active=active,sites=receipts,pin_s=tic-t,preflight_s=t1-tic,
                 commit_s=t2-t1,verify_s=t3-t2,seconds=t3-t,rss=inv.rss())

def recover(segment,sites,config,arm,pins):
    start=time.perf_counter()
    active=verify(segment,sites,pins,arm)
    launch=time.perf_counter()
    args=[sys.executable,'-B','live_inverse.py',segment.name,','.join(map(str,sites)),config]
    params={}
    with subprocess.Popen(args,stdout=subprocess.PIPE,stdin=subprocess.DEVNULL,close_fds=True) as p:
        line=p.stdout.readline()
        j.require(line,'no inverse receipt')
        rep=json.loads(line)
        t1=time.perf_counter()
        j.require(rep['method']==arm,'wrong method')
        for i,site,q in zip(sites,rep['sites'],pins,strict=True):
            j.require(site==dict(site=i,entry=q[arm],exit=q['base'],adapter=q['adapter']),'mismatched reconstruction')
            size=j.shape(i)
            raw=p.stdout.read(j.factor_size(size))
            j.require(j.digest(raw).hex()==q['adapter'],'exported factor mismatch')
            params[i]=from_bytes(raw,size)
            del raw
        j.require(not p.stdout.read(1) and p.wait(timeout=20)==0,'export channel')
    t2=time.perf_counter()
    base=verify(segment,sites,pins,'base',params)
    end=time.perf_counter()
    return params,dict(active=active,base=base,reader=rep,seconds=end-start,
           pin_s=launch-start,through_header_s=t1-launch,transfer_s=t2-t1,verify_s=end-t2,
           writer_rss=inv.rss(),combined=inv.rss()+rep['rss'])
