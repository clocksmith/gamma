"""Checked finite phases, framing and origin ordinals of the Inkling library."""
import ctypes as c
import hashlib,os,struct
import numpy as np
from axes import require
from native import ALPH,tiles,sha,CHUNK

lib=c.CDLL(os.environ['CELLS_LIB'])
P=c.c_void_p;I=c.c_int
lib.make_cells.argtypes=[P,P,P]
lib.pairs.argtypes=[I,P,P,P]
lib.intervals.argtypes=[I,P,P,I,P,P,P,P]
lib.assign.argtypes=[I,P,P,P,I,I,I,P,P]
LO,LENGTH,CAST=[np.empty(65536,'<u2') for _ in range(3)]
require(lib.make_cells(LO.ctypes.data,LENGTH.ctypes.data,CAST.ctypes.data)==0,'groups')
for a in (LO,LENGTH,CAST):a.flags.writeable=False
MAGIC=b'ITR3'
HEAD=struct.Struct('<4sBBBBIIII32s32s32s8s')
assert HEAD.size==128
PILOT=133
KIND={'parity':1,'scalar':2,'phase':3}
POW=3**np.arange(12,dtype='u4')
LIMIT=80000000

def digest(*parts):
    h=hashlib.sha256()
    for v in parts:h.update(v)
    return h.digest()
def words(a):
    require(a.ndim==2 and a.dtype==np.uint16 and 0<a.size<=64*3072 and
        a.flags.aligned and a.flags.c_contiguous,'strip')
def offsets(a,d,rev):
    words(a)
    require(type(rev)==bool and d.shape==a.shape and d.dtype==np.float64 and
                   d.flags.aligned and d.flags.c_contiguous,'model sum')
    out=[np.empty_like(a) for _ in range(4)]
    bad=lib.intervals(a.size,a.ctypes.data,d.ctypes.data,rev,*(v.ctypes.data for v in out))
    require(not bad,'not encodable '+str(bad))
    return out

def coord(a):
    words(a)
    tmp=np.empty(a.size,'u4')
    loc=np.empty(a.size,'u4')
    n=lib.pairs(a.size,a.ctypes.data,tmp.ctypes.data,loc.ctypes.data)
    require(n>8*PILOT//2 and 2*n<=a.size,'available pairs')
    return loc[:2*n].reshape(n,2)

def rank(m,pos):
    x=pos.ravel();y=m.ravel()
    v=0;k=1
    for j in np.flatnonzero(y>1):
        v+=k*int(x[j]);k*=int(y[j])
    require(v<k,'digit bounds')
    n=(k-1).bit_length()
    return n,v.to_bytes((n+7)//8,'little')
def starting(a,d,bits,stream):
    require(len(stream)==(bits+7)//8,'origin length')
    _,first,m,_=offsets(a,d,True)
    x=first.ravel();y=m.ravel()
    R=int.from_bytes(stream,'little');K=1
    for j in np.flatnonzero(y>1):
        R,v=divmod(R,int(y[j]))
        K*=int(y[j])
        x[j]+=v
    require(not R and (K-1).bit_length()==bits,'origin count')
    return ALPH[first]

def ordered(a,d):
    y,_,m,idx=offsets(a,d,False)
    return y,*rank(m,idx)

def slots(size,mode):
    return ((size+18)//19)*96 if mode==3 else size*(8//mode)
def room(count,mode):
    return ((count//96)*19 if mode==3 else count//(8//mode))-PILOT

def labels(stream,mode):
    n=len(stream)
    if mode==3:
        raw=stream+bytes(-n%19)
        v=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little').reshape(-1,19).astype('u4')
        signs=(v<<np.arange(19,dtype='u4')).sum(1,dtype='u4')
        return ((signs[:,None]//POW)%3).astype('u1').ravel()
    v=np.unpackbits(np.frombuffer(stream,'u1'),bitorder='little')
    return v if mode==1 else v[::2]+2*v[1::2]

def unpack(v,mode,n):
    if mode==3:
        b=(v.reshape(-1,12)*POW).sum(1,dtype='u4')
        require(not np.any(b>=2**19),'invalid ternary digit')
        raw=((b[:,None]>>np.arange(19,dtype='u4'))&1).astype('u1').ravel()
    elif mode==2:
        raw=np.empty(len(v)*2,'u1')
        raw[::2]=v&1;raw[1::2]=v>>1
    else:raw=v
    data=np.packbits(raw,bitorder='little').tobytes()
    require(len(data)>=n and not any(data[n:]),'padding')
    return data[:n]

def read(a,pairs,mode,size):
    v=np.empty(slots(size,mode),'u1')
    require(len(v)<=len(pairs),'bad stream length')
    require(lib.assign(a.size,a.ctypes.data,pairs.ctypes.data,v.ctypes.data,len(v),mode,0,None,None)==0,'read')
    return unpack(v,mode,size)

def frame_prefix(site,t,mode,mask,length,cursor,take,n,identity,base):
    return HEAD.pack(MAGIC,site,t,mode,mask,length,cursor,take,n,identity,base,bytes(32),bytes(8))[:-40]

def install(y,q,d,site,t,mode,mask,stream,identity,cursor,take,n,bits,audit):
    pairs=coord(y)
    require(0<=cursor<=cursor+take<=len(stream)<=LIMIT and take+len(bits)<=room(len(pairs),mode),'capacity')
    prefix=frame_prefix(site,t,mode,mask,len(stream),cursor,take,n,identity,digest(q))
    body=stream[cursor:cursor+take]+bits
    pkt=prefix+digest(prefix,LO[y],body)+bytes(13)+body
    data=labels(pkt,mode)
    require(len(data)<=len(pairs),'framed capacity')
    new=y.copy()
    require(lib.assign(y.size,new.ctypes.data,pairs.ctypes.data,data.ctypes.data,len(data),mode,
                       1,d.ctypes.data,q.ctypes.data)==0,'placement')
    report=None
    if audit:
        where=pairs[:len(data)]
        # Independent reading using the entire table of reachable colorings.
        a=new.ravel()[where]
        u,v=(a-LO[a]).T
        if mode==3:actual=np.array([[0,1,2],[2,1,0],[0,1,2]],'u1')[u,v]
        elif mode==2:actual=(u&1)+2*(v&1)
        else:actual=v&1
        require(np.array_equal(actual,data),'independent label')
        diff=abs(new.astype('i4')-y)
        moves=diff.ravel()[where].sum(1)
        n2=int((moves==2).sum())
        require(int(diff.max())<=1 and moves.sum()==diff.sum() and
                (mode==2 or not n2) and np.array_equal(CAST[new],CAST[y]) and
                np.array_equal(LO[new],LO[y]),'one step')
        def err(w):return float(np.square(w).sum(dtype='f8'))
        a=y.view('f2').astype('f8');b=new.view('f2').astype('f8')
        truth=q.view('f2').astype('f8')+d
        require(np.array_equal(truth.astype('<f2').view('u2'),y),'reference')
        report=dict(pairs=len(pairs),used=len(data),two=n2,moves=int(diff.sum()),peak=int(diff.max()),
             spare=room(len(pairs),mode)-len(body),aliases=n,rank_bytes=len(bits),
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
