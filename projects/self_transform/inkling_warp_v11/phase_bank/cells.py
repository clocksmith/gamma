"""Word-preserving transitions on the first bank's fixed order and inverse stream."""
import numpy as np
import codes
from coords import (lib,require,words,coord,sha,starting,ordered,digest,tiles,LIMIT,
                    PILOT,HEAD,LO,LENGTH,CAST,P,I)

lib.blocks.argtypes=[I,P,P,P,I,I,I,I,I,P,P,P,P,P]
MAGIC=b'BK06'

def slots(size,mode):return size*(4 if mode==6 else 6)
def room(count,mode):return count//slots(1,mode)-PILOT

def transform(y,pairs,mode,data,d=None,q=None):
    words(y)
    k,phase,both=codes.shape(mode)
    write=q is not None
    require(data.dtype==np.uint8 and data.flags.c_contiguous and data.ndim==1 and
            (write or data.flags.writeable) and pairs.dtype==np.uint32 and pairs.ndim==2 and
            pairs.shape[1]==2 and pairs.flags.c_contiguous and pairs.flags.aligned and
            len(pairs)>=slots(len(data),mode),'framed bounds')
    if write:
        words(q)
        require(y.flags.writeable and y.shape==q.shape==d.shape and
           d.dtype==np.float64 and d.flags.c_contiguous and d.flags.aligned,'placement shape')
    rc=lib.blocks(y.size,y.ctypes.data,pairs.ctypes.data,data.ctypes.data,len(data),k,phase,both,
            write,d.ctypes.data if write else None,q.ctypes.data if write else None,
            *(t.ctypes.data for t in codes.tables(mode)))
    require(rc==0,'block step '+str(rc))

def read(a,pairs,mode,size):
    v=np.empty(size,'u1')
    transform(a,pairs,mode,v)
    return v.tobytes()

def independent(a,where,mode):
    obs=a.ravel()[where]
    u,v=(obs-LO[obs]).T
    k,phase,both=codes.shape(mode)
    digits=np.array([[0,1,2],[2,1,0],[0,1,2]],'u1')[u,v] if phase else (u&1)+2*(v&1)
    packed=digits.reshape(-1,k) @ (4**np.arange(k,dtype='u2'))
    decoded=codes.tables(mode)[0][packed]
    require(np.all(decoded<(16 if k==3 else 256)),'reachable')
    if k==3:decoded=decoded[::2]+16*decoded[1::2]
    return decoded.astype('u1').tobytes()

def install(y,q,d,site,t,mode,mask,stream,identity,cursor,take,n,bits,audit):
    pairs=coord(y)
    require(0<=cursor<=cursor+take<=len(stream)<=LIMIT and take+len(bits)<=room(len(pairs),mode),'capacity')
    prefix=HEAD.pack(MAGIC,site,t,mode,mask,len(stream),cursor,take,n,identity,digest(q),
                     bytes(32),bytes(8))[:-40]
    body=stream[cursor:cursor+take]+bits
    pkt=prefix+digest(prefix,LO[y],body)+bytes(13)+body
    used=slots(len(pkt),mode)
    new=y.copy()
    transform(new,pairs,mode,np.frombuffer(pkt,'u1'),d,q)
    report=None
    if audit:
        where=pairs[:used]
        require(independent(new,where,mode)==pkt,'independent read')
        diff=abs(new.astype('i4')-y)
        moves=diff.ravel()[where].sum(1)
        n2=int((moves==2).sum())
        require(int(diff.max())<=1 and moves.sum()==diff.sum() and (mode>=6 or not n2)
             and np.array_equal(CAST[new],CAST[y]) and np.array_equal(LO[new],LO[y]),'one step')
        def err(w):return float(np.square(w).sum(dtype='f8'))
        a=y.view('f2').astype('f8');b=new.view('f2').astype('f8')
        truth=q.view('f2').astype('f8')+d
        require(np.array_equal(truth.astype('<f2').view('u2'),y),'reference')
        report=dict(pairs=len(pairs),used=used,two=n2,moves=int(diff.sum()),peak=int(diff.max()),
             spare=room(len(pairs),mode)-len(body),aliases=n,rank_bytes=len(bits),framed=len(pkt),
             displacement=err(b-a),max_delta=float(np.max(abs(b-a))),change=err(d),
             peak_error=float(np.max(abs(b-truth))),ordinary_error=err(a-truth),error=err(b-truth))
    return new,report

def extract(z,site,t,mode):
    pairs=coord(z)
    l=slots(PILOT,mode)
    h=read(z,pairs,mode,PILOT)
    magic,i,j,k,mask,L,cursor,take,n,ident,base,proof,pad=HEAD.unpack(h[:HEAD.size])
    require(magic==MAGIC and (i,j,k)==(site,t,mode) and 1<=mask<=7 and not any(pad+h[HEAD.size:]),'header')
    need=take+(n+7)//8
    require(0<=cursor<=cursor+take<=L<=LIMIT and need<=room(len(pairs),mode),'declared length')
    body=read(z,pairs[l:],mode,need)
    require(digest(h[:88],LO[z],body)==proof,'frame integrity')
    return (mask,L,ident),cursor,body[:take],(n,body[take:],base)
