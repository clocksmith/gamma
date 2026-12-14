"""Measure one host layout at a time. No model calls, prompt selection or payload writes."""
from pathlib import Path
import ctypes,gc,time,json,sys
import numpy as np
import torch
import coords
import sources as src
import serve_counts as count
from partitions import pins,CHOICES
from coords import require,digest,tiles,ordered,starting,PILOT

def select(which):
    ptr=ctypes.c_void_p
    lib=coords.lib
    lib.boundary.argtypes=[ctypes.c_int,ptr,ptr,ptr]
    base,size,cast=[np.zeros(65536,dtype='<u2') for _ in range(3)]
    n=lib.boundary(CHOICES.index(which),*(x.ctypes.data for x in (base,size,cast)))
    # Nonfinite inputs are rejected in all arms regardless of NaN payload.
    cast[(np.arange(65536)&32767)>=31744]=0
    now=dict(runs=n,words=len(base),starts=digest(base).hex(),
             widths=digest(size.astype('u1')).hex(),casts=digest(cast).hex())
    require(now==pins(which),'finite partitions')
    return now

def inspect(start,sites,arrays,length,mask,initial,layout):
    began=time.monotonic()
    addresses=[];regions=[];hashes=[];ranges=[]
    for i,site in enumerate(sites):
        flat=count.hashlib.sha256()
        at=len(addresses)
        for sl in tiles(len(site)):
            q=site[sl]
            d=src.delta(arrays,i,sl,site.shape[1],mask)
            y,n,b=ordered(q,d)
            require(np.array_equal(q,starting(y,d,n,b)),'exact inverse')
            flat.update(y)
            x=src.addresses(y)
            addresses.append(x)
            regions.append((q.size,len(x)//2,n))
        hashes.append(flat.hexdigest())
        ranges.append((at,len(addresses)))
        count.require_budget(start)
    original=src.read('../phase_many/observed/s%02d.json'%mask)
    require(original['ordinary']==hashes,'ordinary baseline changed')
    index=np.array(regions,dtype='<u4')
    file='strips-%02d.bin'%mask
    stats=count.distribution(regions,length,addresses)
    if stats['proportional']:
        used=(index[:,2].astype('i8')+7)//8+PILOT
        charge=used+count.portions(length,index[:,1].astype('i8')-used)
        idle=np.zeros(171,dtype='i8')
        for i,(lo,hi) in enumerate(ranges):
            if hashes[i]==initial[i]:
                for j in range(lo,hi):
                    idle+=np.bincount(addresses[j][:2*charge[j]],minlength=171)
        stats['unchanged']=idle.tolist()
    stats.update(ordinary=hashes,mask=mask,shape_sha=digest(index).hex(),arrays=len(sites),
                 lengths=file,rss=count.rss(),wall_s=time.monotonic()-began)
    if layout=='left':
        require(all(stats[k]==v for k,v in original.items() if k not in ('rss','wall_s')),'old layout')
    with (count.DEST/file).open('xb') as f:f.write(index)
    count.save('s%02d.json'%mask,stats)
    print(layout,mask,stats['proportional'],stats['spare'],'rss',count.rss(),
          'elapsed',round(time.monotonic()-start,2),flush=True)

def main():
    start=time.monotonic()
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    root=Path('observed')
    root.mkdir()
    sites=src.load(True)
    original=[digest(x).hex() for x in sites]
    t1=time.monotonic()
    frame=src.stream()
    arrays,sig=src.decode(frame)
    stamp=digest(frame).hex()
    t2=time.monotonic()
    count.require_budget(start)
    for layout in CHOICES:
        count.DEST=root/layout
        count.DEST.mkdir()
        test=select(layout)
        for mask in range(1,16):
            inspect(start,sites,arrays,len(frame),mask,original,layout)
            gc.collect()
        require(original==[digest(x).hex() for x in sites] and stamp==digest(frame).hex(),'mutated source')
        count.require_budget(start)
        count.save('inventory.json',dict(volume=src.VOLUME,strips=src.COUNT,initial=original,sha=stamp,
                 length=len(frame),hashes=sig,fetch_s=t1-start,prepare_s=t2-t1,elapsed_s=time.monotonic()-start,
                 rss=count.rss(),torch=str(torch.__version__),numpy=np.__version__,platform=sys.platform,layout=test))

if __name__=='__main__':
    require(sys.argv[1:]==['--pipe'],'pinned pipe only')
    main()
