"""One resident tensor per site. Verify all destinations before committing any layer."""
from collections import Counter
from pathlib import Path
import gc,hashlib,json,resource,sys,time
import numpy as np
import library as bank
import codes
import cells as c
from coords import require
import native

def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
def pin(sites):
    return [c.sha(w) for w in sites]
def inputs(sites,mode,mask,parse):
    frame=None
    stream=bytearray()
    digits=[]
    for i,w in enumerate(sites):
        tapes=[]
        for t,sl in enumerate(c.tiles(len(w))):
            k,offset,b,info=c.extract(w[sl],i,t,mode)
            if frame is None:frame=k
            require(k==frame and offset==len(stream),'incompatible framing')
            stream.extend(b)
            tapes.append(info)
        digits.append(tapes)
    require(len(stream)==frame[1] and mask==frame[0] and c.digest(stream)==frame[2],'carrier identity')
    stream=bytes(stream)
    arrays,sig=parse(stream)
    return stream,arrays,sig,digits

def path(sites,mode,old,new,stream,arrays,digits,base,commit,external,delta):
    identity=c.digest(stream)
    out=[]
    audit=[]
    volume=sum(x.size for x in sites)
    pos=0
    for i,w in enumerate(sites):
        clean=hashlib.sha256()
        target=hashlib.sha256()
        deployed=hashlib.sha256()
        stat=Counter();stat['spare']=10**9
        tally=Counter()
        for t,sl in enumerate(c.tiles(len(w))):
            # Read one tile before overwriting it. No later tile needs these entries.
            if old:
                n,code,match=digits[i][t]
                q=c.starting(w[sl],delta(arrays,i,sl,w.shape[1],old),n,code)
                require(c.digest(q)==match,'starting cell selection')
            else:q=w[sl]
            clean.update(q)
            if new:
                d=delta(arrays,i,sl,w.shape[1],new)
                y,n,b=c.ordered(q,d)
                target.update(y)
                a=pos*len(stream)//volume
                pos+=q.size
                length=pos*len(stream)//volume-a
                z,record=c.install(y,q,d,i,t,mode,new,stream,identity,a,length,n,b,not commit)
                if not commit:
                    if external:
                        original,_,m,*_=native.inspect(q,d,0)
                        require(np.array_equal(original,y),'independent ordinary')
                        tally.update(m[m>1].tolist())
                    record.update(strips=1,body=length,capacity=c.room(record['pairs'],mode),
                                   raw_words=q.size)
                    for k,v in record.items():
                        if k in ('peak','peak_error','max_delta'):stat[k]=max(stat[k],v)
                        elif k=='spare':stat[k]=min(stat[k],v)
                        else:stat[k]+=v
            else:
                z=q
                target.update(q)
            deployed.update(z)
            if commit:w[sl]=z
        require(clean.hexdigest()==base[i],'wrong original')
        out.append(deployed.hexdigest())
        if not commit:
            audit.append(dict(site=i,ordinary=target.hexdigest(),active=out[-1],shape=list(w.shape),
                             metrics=dict(stat) if new else {},external=sorted(tally.items())))
    return out,audit

def change(sites,mode,old,new,digests,base,physical,release=None,external=False,
           parse=bank.parse,delta=bank.delta):
    t0=time.perf_counter()
    require(0<=old<=7 and 0<=new<=7 and old!=new and mode in codes.MODES,'operation')
    require(bool(old)==(release is None) and len(digests)==len(base)==len(sites),'input state')
    limits=sorted((w.ctypes.data,w.ctypes.data+w.nbytes) for w in sites)
    require(all(a[1]<=b[0] for a,b in zip(limits,limits[1:])) and all(
       w.flags.writeable and w.flags.c_contiguous and w.dtype==np.uint16 for w in sites),'ownership')
    require(pin(sites)==digests,'different active state')
    t1=time.perf_counter()
    if old:
        stream,arrays,sig,digits=inputs(sites,mode,old,parse)
    else:
        stream=release[-1]
        require(len(release)==1 and digests==base,'starter')
        arrays,sig=parse(stream)
        digits=None
    require(sig==physical and len(stream)<=c.LIMIT,'original adapters')
    t2=time.perf_counter()
    result,proof=path(sites,mode,old,new,stream,arrays,digits,base,False,external,delta)
    require(pin(sites)==digests and (new or result==base),'preflight')
    t3=time.perf_counter()
    worker,_=path(sites,mode,old,new,stream,arrays,digits,base,True,False,delta)
    t4=time.perf_counter()
    require(result==worker==pin(sites),'commit')
    blen=len(stream)
    ident=c.sha(stream)
    # Export is consumed only at the true root. All other frames are self-contained.
    returned=[] if new else [stream]
    if not old:release.pop()
    del stream,arrays,digits
    gc.collect()
    t5=time.perf_counter()
    return result,returned,dict(old=old,new=new,mode=mode,from_sha=digests,to_sha=result,
            adapter=sig,compressed=ident,bytes=blen,proof=proof,
            pin_s=t1-t0,extract_s=t2-t1,preflight_s=t3-t2,write_s=t4-t3,
            check_s=t5-t4,seconds=t5-t0,rss=rss())
