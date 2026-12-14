"""Tiled writer and inverse. No consumer needs a clean projection or the adapter to undo."""
import time,hashlib
from pathlib import Path
import numpy as np
from joint import (digest,ARMS,MODES,core,shape,require,plane,materialize,factor_size,
                   compress,expand,insert,extract,intervals,rank,unrank,FORMAT,fragment)

def configuration(path,expected):
    data=Path(path).read_bytes()
    require(len(data)==96 and digest(data).hex()==expected,'learned coefficients')
    v=np.frombuffer(data,'u1').reshape(3,32)
    return dict(zip(MODES,v,strict=True))

def validate(w,site,dimensions=None):
    s=shape(site) if dimensions is None else dimensions
    require(w.dtype==np.uint16 and w.flags.c_contiguous and w.flags.writeable
            and w.flags.aligned and w.shape==s and not s[0]%core.CHUNK,'projection storage')
    return s

def check_sets(q,d,y,first,m,pos,table):
    # Independent numerical interval endpoints and exclusions via the BF16 cast table.
    ordinary=(q.view('f2').astype('<f8')+d).astype('<f2').view('<u2')
    require(np.array_equal(ordinary,y) and np.all(first.astype('i4')+m<=len(core.ALPH))
            and np.all(m>pos) and np.array_equal(core.ALPH[first+pos],q),'origin coordinates')
    eligible=table[y]==table[y^1]
    mask=65535-eligible.astype('u2')
    def inside(x):
        v=(core.ALPH[x].view('f2').astype('f8')+d).astype('f2').view('u2')
        return ((v^y)&mask)==0
    last=first+m-1
    for b in (first,last):require(inside(b).all(),'incompatible endpoint')
    for j in (first.astype('i4')-1,last.astype('i4')+1):
        exists=(j>=0)&(j<len(core.ALPH))
        require(not (exists&inside(j.clip(0,len(core.ALPH)-1))).any(),'incomplete interval')
    return int(eligible.sum())

def dist(v):
    return float(np.square(v).sum(dtype='f8'))

def audit(w,raw,site,table,dimensions=None):
    """File-side check before the first write. Keep only numbers and digests."""
    tic=time.perf_counter()
    s=validate(w,site,dimensions)
    ab=materialize(raw,s)
    original=hashlib.sha256()
    casts=hashlib.sha256()
    admitted=0
    energy=error=0.
    modified=0
    for sl in core.tiles(len(w)):
        q=w[sl]
        d=core.change(ab,sl)
        y,first,m,pos=intervals(q,d,False)
        admitted+=check_sets(q,d,y,first,m,pos,table)
        original.update(y)
        casts.update(table[y])
        modified+=int((y!=q).sum())
        energy+=dist(d)
        error+=dist(y.view('f2').astype('f8')-(q.view('f2').astype('f8')+d))
    return dict(initial=digest(w).hex(),adapter=digest(raw).hex(),target=original.hexdigest(),
                casts=casts.hexdigest(),eligible=admitted,ordinary_changes=modified,
                energy=energy,error=error,audit_s=time.perf_counter()-tic)

def step(w,ab,site,arm,codec,payload,fsig,config,commit,table,examine):
    h=hashlib.sha256()
    reference=hashlib.sha256()
    bf=hashlib.sha256()
    T=len(w)//core.CHUNK
    free=bits=aliases=extras=changed=cost=peak=0
    smallest=None
    raw_spare=None
    error=0.
    for t,sl in enumerate(core.tiles(len(w))):
        q=w[sl]
        d=core.change(ab,sl)
        y,first,m,pos=intervals(q,d,False)
        n,b=rank(m,pos)
        if examine:
            ref=y.copy()
            reference.update(y)
            aliases+=int(np.count_nonzero(m>1))
        z,room=insert(q,y,site,t,T,arm,codec,payload,fsig,n,b,config)
        if examine:
            require(np.array_equal(z>>1,ref>>1) and np.array_equal(table[z],table[ref]),'output outside class')
            bf.update(table[z])
            changed+=int((z!=ref).sum())
            square=np.square((z.view('f2').astype('f8')-ref.view('f2'))*2.**24).sum(axis=1)
            require(np.all(square<2.**53),'row cost')
            cost+=sum(map(int,square))
            peak=max(peak,int(square.max()))
            error+=dist(z.view('f2').astype('f8')-(q.view('f2').astype('f8')+d))
            free+=room
            bits+=n
            extras+=len(b)
            v=fragment(t,len(payload),T)
            spare=room-8*(len(b)+v.stop-v.start)
            v=fragment(t,factor_size(w.shape),T)
            offset=room-8*(len(b)+v.stop-v.start)
            raw_spare=offset if raw_spare is None else min(raw_spare,offset)
            smallest=spare if smallest is None else min(smallest,spare)
        h.update(z)
        if commit:w[sl]=z
    info=dict(ordinary=reference.hexdigest(),casts=bf.hexdigest(),offered=free,
            rank_bits=bits,rank_bytes=extras,ambiguous=aliases,frame_bytes=T*FORMAT.size,
            spare=smallest,spare_without_deflate=raw_spare,changes=changed,
            cost=cost,peak=peak,error=error) if examine else {}
    return h.hexdigest(),info

def install(w,raw,site,arm,config,ref,table,dimensions=None):
    tic=time.perf_counter()
    s=validate(w,site,dimensions)
    sig=digest(raw)
    require(digest(w).hex()==ref['initial'] and sig.hex()==ref['adapter'] and arm in ARMS,'wrong source')
    ab=materialize(raw,s)
    codec,data,sizes=compress(raw)
    t1=time.perf_counter()
    expected,info=step(w,ab,site,arm,codec,data,sig,config,False,table,True)
    require(info['ordinary']==ref['target'] and info['casts']==ref['casts'] and
            digest(w).hex()==ref['initial'] and digest(raw)==sig,'preflight')
    t2=time.perf_counter()
    got,_=step(w,ab,site,arm,codec,data,sig,config,True,None,False)
    t3=time.perf_counter()
    require(got==expected and digest(w).hex()==expected and digest(raw)==sig,'commit mismatch')
    t4=time.perf_counter()
    info.update(codec=codec,sizes=sizes,stored=len(data),active=got,
             prepare_s=t1-tic,preflight_s=t2-t1,commit_s=t3-t2,verify_s=t4-t3,seconds=t4-tic)
    return info

def restore(w,site,config,dimensions=None):
    tic=time.perf_counter()
    s=validate(w,site,dimensions)
    active=digest(w)
    T=len(w)//core.CHUNK
    frame=None
    data=bytearray()
    parts=[]
    for i,sl in enumerate(core.tiles(len(w))):
        a,b,c=extract(w[sl],site,i,T,config,factor_size(s))
        if frame is None:frame=a
        require(frame==a,'inconsistent records')
        data.extend(b)
        parts.append(c)
    arm,codec,L,fp=frame
    require(L==len(data),'incomplete adapter')
    raw=expand(data,codec,factor_size(s))
    require(digest(raw)==fp,'factor checksum')
    del data
    ab=materialize(raw,s)
    first=time.perf_counter()
    expected=None
    for commit in (False,True):
        final=hashlib.sha256()
        for i,sl in enumerate(core.tiles(len(w))):
            start,n,b=parts[i]
            normal,lo,m,pos=intervals(w[sl],core.change(ab,sl),True)
            src=unrank(lo,m,n,b)
            require(digest(src)==start,'starting strip')
            final.update(src)
            if commit:w[sl]=src
        if not commit:
            require(digest(w)==active,'state changed during check')
            expected=final.digest()
            ready=time.perf_counter()
    done=time.perf_counter()
    require(expected==final.digest()==digest(w),'restore state')
    stop=time.perf_counter()
    return raw,dict(arm=arm,active=active.hex(),export=fp.hex(),restored=expected.hex(),
                 extract_s=first-tic,preflight_s=ready-first,commit_s=done-ready,
                 verify_s=stop-done,seconds=stop-tic)
