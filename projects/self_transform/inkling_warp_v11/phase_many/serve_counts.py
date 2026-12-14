"""One streaming audit per active set. No installation or question data."""
import gc,hashlib,json,resource,sys,time
from pathlib import Path
import numpy as np
import torch
import sources as src
from coords import require,digest,tiles,ordered,starting,PILOT

DEST=Path('observed')
BUDGET=6*2**30


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)


def save(path,d):
    with (DEST/path).open('x') as f:
        json.dump(d,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')


def require_budget(start):
    require(rss()<BUDGET and time.monotonic()-start<7200,'time or memory limit')


def portions(length,w):
    end=np.cumsum(w,dtype=np.int64)
    require(length>0 and int(end[-1])>0 and 0<=w.min() and length*int(end[-1])<2**63,'allocation arguments')
    output=np.diff((end*length)//end[-1],prepend=0)
    require(output.min()>=0 and int(output.sum())==length,'stream length')
    return output


def distribution(regions,length,ar):
    v=np.array(regions,dtype='i8')
    widths,cap,bits=v.T
    require(len(v)==src.COUNT and sum(widths)==src.VOLUME and len(ar)==len(cap),'volume')
    used=(bits+7)//8+PILOT
    room=cap-used
    residual=room-portions(length,widths)
    direct=dict(failures=int((residual<0).sum()),worst=int(residual.min()))
    spare=int(room.sum())-length
    ok=int(room.min())>=0 and spare>=0
    d=dict(equal=direct,proportional=ok,groups=int(2*cap.sum()),origin_bits=int(bits.sum()),
         origin=int((used-PILOT).sum()),overhead=int(used.sum()),smallest=int(room.min()),spare=spare)
    if ok:
        charge=used+portions(length,room)
        require((cap>=charge).all(),'claimed capacity')
        costs=np.zeros(171,dtype=np.int64)
        for pos,count in zip(ar,charge):
            costs+=np.bincount(pos[:2*count],minlength=171)
        require(int(costs.sum())==2*(length+int(used.sum())),'charge')
        d.update(histogram=costs.tolist(),min_extra=int((cap-charge).min()))
    return d


def inspect(start,sites,arrays,length,mask):
    began=time.monotonic()
    addresses=[]
    regions=[]
    hashes=[]
    for i,site in enumerate(sites):
        flat=hashlib.sha256()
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
        require_budget(start)
    index=np.array(regions,dtype='<u4')
    file='strips-%02d.bin'%mask
    stats=distribution(regions,length,addresses)
    stats.update(ordinary=hashes,mask=mask,shape_sha=digest(index).hex(),arrays=len(sites),
                 lengths=file,rss=rss(),wall_s=time.monotonic()-began)
    with (DEST/file).open('xb') as f:
        f.write(index)
    save('s%02d.json'%mask,stats)
    print('checked',mask,stats['equal'],stats['proportional'],stats['spare'],
          'rss',rss(),'elapsed',round(time.monotonic()-start,2),flush=True)


def main(pipe):
    t0=time.monotonic()
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    DEST.mkdir()
    sites=src.load(pipe)
    original=[digest(x).hex() for x in sites]
    t1=time.monotonic()
    frame=src.stream()
    arrays,sig=src.decode(frame)
    stamp=digest(frame).hex()
    t2=time.monotonic()
    require_budget(t0)
    for mask in range(1,16):
        inspect(t0,sites,arrays,len(frame),mask)
        gc.collect()
    require(original==[digest(x).hex() for x in sites] and stamp==digest(frame).hex(),'read-only')
    require_budget(t0)
    save('inventory.json',dict(volume=src.VOLUME,strips=src.COUNT,initial=original,sha=stamp,
         length=len(frame),hashes=sig,fetch_s=t1-t0,prepare_s=t2-t1,elapsed_s=time.monotonic()-t0,rss=rss(),
         torch=str(torch.__version__),numpy=np.__version__,platform=sys.platform))


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--pipe']),'use --pipe or local MODEL')
    main(bool(sys.argv[1:]))
