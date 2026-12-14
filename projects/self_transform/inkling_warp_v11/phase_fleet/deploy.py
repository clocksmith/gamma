"""Single-owner numerical transition engine. All-pair installation and peel.
The only durable mutable values at an active boundary are the deployed words.
The writer reconstructs the original strip on demand, never the whole matrix.
"""
import gc,hashlib,json,os,resource,struct,subprocess,sys,time
from pathlib import Path
import numpy as np
import labels,reader,writer
import sources as src
from coords import LO,CAST,coord,digest,ordered,starting,tiles,require,PILOT

GI=2**30
LIMIT=6*3600
OUT=Path('archive')
now=time.monotonic


def verify_cast():
    # Separate vectorized binary16 to BF16 reference, including subnormals.
    words=np.arange(65536,dtype='<u2')
    safe=(words&32767)<31744
    orig=words[safe].view('<f2').astype('<f4').view('<u4')
    top=orig>>16
    low=orig&65535
    bf=top+((low>32768)|((low==32768)&(top%2==1)))
    require(np.array_equal(CAST[safe],bf),'BF16 conversion')


def flatten(m):
    return digest(*[bytes.fromhex(x) for x in m]).hex()


def signatures(sites):
    return [digest(v).hex() for v in sites]


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)


def within(began,child=0):
    require(rss()+child<6*GI and now()-began<LIMIT,'process or time ceiling')


def outside(sites,expected,kind,mask,signature):
    """An independently started interpreter receives no packet, starting
    arrays, path history, decoded factors, hash target, mode or mask.
    """
    require(tuple(x.shape for x in sites)==reader.SHAPES,'public projection schema')
    allow={'PYTHONPATH','CELLS_LIB','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','PATH','TMPDIR','LANG','LC_ALL'}
    env={k:v for k,v in os.environ.items() if k in allow}
    with subprocess.Popen([sys.executable,'-B','reader.py'],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as job:
        try:
            for site in sites:
                for sl in tiles(len(site)):
                    p=memoryview(site[sl]).cast('B')
                    require(job.stdin.write(p)==len(p),'short input')
        finally:
            job.stdin.close()
        data=job.stdout.read(reader.TRAILER.size)
        require(len(data)==reader.TRAILER.size,'reader result')
        magic,arm,m,n,count,sha,peak=reader.TRAILER.unpack(data)
        require(magic==b'OUT4' and (arm,m)==(kind,mask) and count==src.COUNT and
                sha.hex()==signature and 0<n<=80000000,'reader schema')
        frame=job.stdout.read(n)
        require(digest(frame)==sha and len(frame)==n,'wrong stream')
        ranks=[]
        for site in sites:
            for sl in tiles(len(site)):
                bits,base=reader.INDEX.unpack(job.stdout.read(reader.INDEX.size))
                require(bits<=14*site[sl].size,'bit count')
                digits=job.stdout.read((bits+7)//8)
                require(len(digits)==(bits+7)//8,'truncated digits')
                ranks.append((bits,base,digits))
        require(not job.stdout.read(1) and job.wait()==0,'extra data')
        require(signatures(sites)==expected,'unstable read')
        return frame,ranks,peak


def original(z,arrays,i,sl,mask,rank):
    if mask==0:
        require(rank is None,'stale origin data')
        return z
    bits,ref,x=rank
    d=src.delta(arrays,i,sl,z.shape[1],mask)
    q=starting(z,d,bits,x)
    require(digest(q)==ref,'bad starting bytes')
    return q


def reserve(sites,arrays,old,new,ranks,length,base):
    room=[]
    for i,site in enumerate(sites):
        check=hashlib.sha256()
        for sl in tiles(len(site)):
            q=original(site[sl],arrays,i,sl,old,ranks[len(room)])
            check.update(q)
            d=src.delta(arrays,i,sl,site.shape[1],new)
            y,_,r=ordered(q,d)
            free=len(coord(y))//4-PILOT-len(r)
            require(free>=0,'negative strip room')
            room.append(free)
        require(check.hexdigest()==base[i],'original projection')
    require(0<length<=sum(room),'bank too large')
    ends=[0]
    cursor=0
    for cap in room:
        cursor+=cap
        ends.append(cursor)
    total=ends[-1]
    ends=[x*length//total for x in ends]
    require(all(0<=b-a<=c for a,b,c in zip(ends,ends[1:],room)) and ends[-1]==length,'reservation')
    return ends,total-length


def audit(y,z,q,d,stats):
    def sq(r):
        return float(np.square(r).sum(dtype='f8'))
    target=q.view('<f2').astype('<f8')+d
    a=y.view('<f2').astype('<f8')
    b=z.view('<f2').astype('<f8')
    gap=abs(y.astype('<i4')-z)
    require(np.array_equal(target.astype('<f2').view('<u2'),y) and np.array_equal(CAST[z],CAST[y])
            and np.array_equal(LO[z],LO[y]) and int(gap.max())<=1,'physical agreement')
    moved=gap.ravel()[coord(y)[:4*PILOT]]
    stats['header']+=int(moved.sum())
    stats['moves']+=int(gap.sum())
    stats['max_step']=max(stats['max_step'],int(gap.max()))
    stats['squared']+=sq(a-b)
    stats['ordinary_error']+=sq(a-target)
    stats['error']+=sq(b-target)
    stats['peak']=max(stats['peak'],float(np.max(abs(a-b))))
    stats['cast']+=z.size


def transform(sites,arrays,old,new,ranks,base,params,packet,layout,commit=None):
    """Run completely before any write. Repeat with all parameters unchanged."""
    result=[]
    ordinary=[]
    traces=[]
    pos=0
    key=digest(packet)
    witness=reader.Reader(params.public) if params is not None and commit is None else None
    for i,site in enumerate(sites):
        info=dict(header=0,moves=0,max_step=0,squared=0.,ordinary_error=0.,error=0.,peak=0.,
                  cast=0,origin=0,received=0,nbits=0)
        a=hashlib.sha256()
        b=hashlib.sha256()
        c=hashlib.sha256()
        for t,sl in enumerate(tiles(len(site))):
            q=original(site[sl],arrays,i,sl,old,ranks[pos])
            a.update(q)
            if new:
                d=src.delta(arrays,i,sl,site.shape[1],new)
                y,n,r=ordered(q,d)
                k=layout[pos]
                qty=layout[pos+1]-k
                z=params.place(y,q,d,i,t,packet,key,k,qty,n,r)
                if commit is None:
                    audit(y,z,q,d,info)
                    f,e=witness.extract(z,i,t)
                    require(f==packet[k:k+qty] and e==reader.INDEX.pack(n,digest(q))+r,'written digit')
                    info['received']+=qty
                    info['nbits']+=n
                    info['origin']+=len(r)
            else:
                y=z=q
            b.update(y)
            c.update(z)
            if commit is not None:site[sl]=z
            pos+=1
        require(a.hexdigest()==base[i],'predecessor')
        result.append(c.hexdigest())
        ordinary.append(b.hexdigest())
        traces.append(info)
        if commit is not None:
            require(result[-1]==commit[i] and digest(site).hex()==commit[i],'unrepeatable commit')
    require(pos==len(ranks),'partition')
    if new and commit is None:
        require(witness.key==(params.mode,new,len(packet),key) and witness.position==len(packet),'witness')
    if not new:require(result==base,'return')
    return result,ordinary,traces


def transition(sites,base,active,old,new,mode,public,identity,export,start):
    t=now()
    require((not old)==bool(export) and 0<=old<16 and 0<=new<16 and old!=new,'state')
    require(signatures(sites)==active,'altered active matrix')
    peak=0
    if old:
        frame,ranks,peak=outside(sites,active,mode,old,identity)
    else:
        frame=export.pop()
        ranks=[None]*src.COUNT
    t1=now()
    require(digest(frame).hex()==identity and not export,'stream identity')
    arrays,hashes=src.decode(frame)
    index=sum(len(r[2])+reader.INDEX.size for r in ranks if r is not None)
    t2=now()
    within(start,peak)
    if new:
        params=writer.Writer(public,mode,new)
        layout,spare=reserve(sites,arrays,old,new,ranks,len(frame),base)
        entry=digest(np.array(layout,dtype='<u4')).hex()
        memory=params.workspace
    else:
        params=layout=entry=None
        spare=memory=0
    t3=now()
    result,ordinary,details=transform(sites,arrays,old,new,ranks,base,params,frame,layout)
    require(signatures(sites)==active and digest(frame).hex()==identity,'interrupted preflight')
    within(start,peak)
    t4=now()
    transform(sites,arrays,old,new,ranks,base,params,frame,layout,commit=result)
    require(result==signatures(sites),'final digest')
    if not new:export.append(frame)
    t5=now()
    within(start,peak)
    rec=dict(arm=mode,old=old,new=new,read_s=t1-t,unpack_s=t2-t1,plan_s=t3-t2,preflight_s=t4-t3,
             commit_s=t5-t4,total_s=t5-t,child=peak,parent=rss(),rank_buffer=index,
             choice_tables=memory,available=spare,layout=entry,frame=identity,adapters=hashes,
             ordinary=ordinary,installed=result,details=details if new else [])
    return result,rec


def save(name,rec):
    with (OUT/name).open('x') as f:
        json.dump(rec,f,sort_keys=True,indent=1,allow_nan=False)
        f.write('\n')


def main(pipe):
    import torch
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    verify_cast()
    start=now()
    OUT.mkdir()
    public=Path('decoder.bin').read_bytes()
    require(len(public)==1376 and tuple(src.fourth.SHAPES.values())==reader.SHAPES,'public schema')
    sites=src.load(pipe)
    base=signatures(sites)
    t=now()
    export=[src.stream()]
    identity=digest(export[0]).hex()
    length=len(export[0])
    u=now()
    within(start)
    active=base
    for mode in labels.NAME:
        seen={0:base}
        old=0
        for j,new in enumerate(labels.STATES):
            active,info=transition(sites,base,active,old,new,mode,public,identity,export,start)
            require(active==seen.setdefault(new,active),'different path')
            require(len(export)==int(not new),'only at base')
            save('%d-%02d.json'%(mode,j),info)
            old=new
            print(mode,j,new,flatten(active)[:12],sum(d['moves'] for d in info['details']),
                  'time',round(info['total_s'],2),'elapsed',round(now()-start,1),'RSS',rss(),flush=True)
            del info
            gc.collect()
        require(active==base and digest(export[0]).hex()==identity,'exit')
    within(start)
    save('conclusion.json',dict(initial=base,length=length,sha=identity,
        library_s=u-t,acquire_s=t-start,total_s=now()-start,rss=rss(),python=sys.version,torch=str(torch.__version__),
        numpy=np.__version__,platform=sys.platform,decoder=digest(public).hex()))


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--pipe']),'expected --pipe or local MODEL')
    main(bool(sys.argv[1:]))
