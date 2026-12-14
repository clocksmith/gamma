"""One three-site learned partition per packet. C consumes only validated immutable bytes."""
from __future__ import annotations
import numpy as np
import ctypes as c
from pathlib import Path
import threading,struct,time,hashlib
from dataclasses import dataclass
from program12 import GRID,LIMIT,PIN,HEADER,STEP,KINDS,sha,anchors
from handoff import need
from grouping import H,W
from typing import NamedTuple
SITES=(11,17,23)
SIZE=4092
MODES=KINDS+('wide',)


def pack(u,bits):
    x=np.asarray(u)
    need(x.ndim==1 and len(x)*bits%8==0 and x.dtype.kind in 'iu' and
         x.min()>=0 and x.max()<1<<bits,'codebook')
    return np.packbits(((x.astype('i4')[:,None]>>np.arange(bits))&1).ravel(),bitorder='little').tobytes()


def unpack(data,bits):
    a=np.unpackbits(np.frombuffer(data,'u1'),bitorder='little').reshape(-1,bits)
    return (a@(1<<np.arange(bits))).astype('u1')


def digits(u):
    need(u.shape==(W//2,) and u.dtype.kind in 'iu' and u.min()>=0 and u.max()<10,'digit')
    s=u.reshape(-1,12).astype('i8')@(10**np.arange(12))
    return b''.join(int(x).to_bytes(5,'little') for x in s)


def decode_digits(data):
    v=np.frombuffer(data,'u1').reshape(-1,5)@(256**np.arange(5))
    need(len(v)==128 and np.max(v)<10**12,'non-canonical')
    return ((v[:,None]//(10**np.arange(12)))%10).astype('u1').ravel()


def signed(a):
    return ((a^2048)-2048)


@dataclass(frozen=True)
class Part:
    site:int
    axis:int
    mode:int
    shift:int
    row:bytes
    col:bytes
    coeff:bytes

    @property
    def m(self):return 10 if self.mode==5 else 8

    def arrays(self):
        return (np.frombuffer(self.row,'u1'),np.frombuffer(self.col,'u1'),
                np.frombuffer(self.coeff,'<i4').reshape(4,self.m,5))

    def wire(self):
        need(self.site in SITES and self.axis in range(4) and self.mode in range(6)
             and self.shift in range(10),'step metadata')
        r,codes,x=self.arrays()
        need(len(r)==H and len(codes)==W//2 and len(self.coeff)==80*self.m,'wrong size')
        k=self.mode
        if k in (0,5):need(not x[:,:,:3].any(),'hidden cycles')
        if k==1:need(not x[:,:,1:3].any(),'hidden waves')
        if k==2:need(not x[:,:,0].any(),'hidden phase')
        need(np.min(x[:,:,:3])>=-128 and np.max(x[:,:,:3])<128 and
             np.min(x[:,:,3:])>=-2048 and np.max(x[:,:,3:])<2048,'amplitudes')
        lead=STEP.pack(self.site,self.axis,self.mode,self.shift)+pack(r,2)
        dx=x[:,:,3]&4095
        dy=x[:,:,4]&4095
        parts=np.stack((dx&255,(dx>>8)|((dy&15)<<4),dy>>4),axis=-1).astype('u1')
        if k==5:
            body=digits(codes)+parts.tobytes()+bytes(8)
        else:
            body=pack(codes,3)+np.concatenate((parts,x[:,:,:3].astype('i1').view('u1')),axis=-1).tobytes()
        need(len(lead+body)==1348,'site frame')
        return lead+body


def section(site,axis,mode,shift,r,codes,coeff):
    m=(10 if mode==5 else 8)
    for x,shape,bound in [(r,(H,),4),(codes,(W//2,),m),(coeff,(4,m,5),4096)]:
        need(x.shape==shape and x.dtype.kind in 'iu' and x.min()>=(-4096 if x is coeff else 0)
             and x.max()<bound,'invalid input')
    part=Part(site,axis,mode,shift,r.astype('u1').tobytes(),
              codes.astype('u1').tobytes(),coeff.astype('<i4').tobytes())
    part.wire()
    return part


def frame(sites):
    need(tuple(a.site for a in sites)==SITES and len({(a.axis,a.mode) for a in sites})==1,'layout')
    raw=HEADER.pack(b'CE12',1,1,3,PIN[:8])+b''.join(s.wire() for s in sites)
    need(len(raw)+32==SIZE,'length')
    return raw+sha(raw)


def read(raw):
    need(type(raw)==bytes and len(raw)==SIZE and sha(raw[:-32])==raw[-32:] and
         HEADER.unpack_from(raw)==(b'CE12',1,1,3,PIN[:8]),'file header')
    p=16
    sites=[]
    for site in SITES:
        k,axis,mode,shift=STEP.unpack_from(raw,p)
        need(site==k and mode<=5 and axis<=3 and shift<=9,'step')
        s=raw[p+4:p+1348]
        r=unpack(s[:576],2)
        if mode==5:
            need(s[-8:]==bytes(8),'reserved')
            codes=decode_digits(s[576:1216])
            bits=np.frombuffer(s[1216:-8],'u1').reshape(4,10,3)
        else:
            codes=unpack(s[576:1152],3)
            bits=np.frombuffer(s[1152:],'u1').reshape(4,8,6)
        coeff=np.zeros((*bits.shape[:2],5),'i4')
        if mode!=5:coeff[:,:,:3]=bits[:,:,3:].view('i1')
        v=bits[:,:,:3].astype('i4')
        coeff[:,:,3]=signed(v[:,:,0]+256*(v[:,:,1]&15))
        coeff[:,:,4]=signed((v[:,:,1]>>4)+16*v[:,:,2])
        sites.append(section(k,axis,mode,shift,r,codes,coeff))
        p+=1348
    need(frame(sites)==raw,'recode')
    return tuple(sites)


def q2wire(v):
    a=abs(v)
    # Recover the f16 scale even if a learned vector used only magnitude three.
    s=float(np.float16(a.min()))
    code=(2*(v>0)+(a>2*s)).astype('u1')
    need(s and np.array_equal(v,s*((code.astype('i4')>>1)*2-1)*(1+2*(code&1))),'two bit code')
    return struct.pack('<e',s)+pack(code,2)


def q2packet(factors):
    need(tuple(factors)==SITES,'factor set')
    raw=HEADER.pack(b'Q212',1,1,3,PIN[:8])
    for k in SITES:
        a,b=factors[k]
        need(a.shape==(W,) and b.shape==(H,),'length')
        raw+=q2wire(a)+q2wire(b)
    need(len(raw)==4060,'length')
    return raw+sha(raw)


class Operation(c.Structure):
    _fields_=[(k,c.c_int) for k in ('axis','mode','shift','labels','sign')]+[
              (k,c.c_char_p) for k in ('row','pair','coeff')]


def kernel(folder):
    lib=c.CDLL(str(Path(folder,'cells.so').resolve()))
    api=lib.cells
    api.restype=c.c_int
    api.argtypes=[c.c_void_p,c.c_int,c.c_int,c.POINTER(Operation),c.c_int,c.c_void_p]
    return api


class Stack:
    """Private live matrices, immutable packets. No other writer allowed while in use."""
    def __init__(self,weights,folder,root=None):
        need(tuple(weights)==SITES and np.little_endian,'platform')
        self._mats=dict(weights)
        for i,q in self._mats.items():
            need(q.shape==(H,W) and q.dtype==np.float32 and q.flags.c_contiguous and q.flags.writeable and q.flags.aligned,'matrix')
            need(all(not np.shares_memory(q,self._mats[k]) for k in SITES if k!=i),'overlap')
        self._call=kernel(folder)
        self._lock=threading.Lock()
        self._stack=()
        self._sha=anchors(self._mats)
        need(root is None or self._sha==root,'base digest')

    def move(self,target):
        """Remove the noncommon suffix in reverse order, then replay the desired suffix."""
        with self._lock:
            tick=time.perf_counter_ns
            start=tick()
            want=tuple(target)
            need(len(want)<=5 and all(type(x) is bytes for x in want),'stack')
            old=self._stack
            n=0
            for a,b in zip(old,want):
                if a!=b:break
                n+=1
            calls=[(read(x),-1) for x in old[n:][::-1]]+[(read(x),1) for x in want[n:]]
            need(0<len(calls)<=10,'empty transition')
            layouts={s[0].axis for s,_ in calls}
            if n:layouts.add(read(old[0])[0].axis)
            need(len(layouts)==1,'mixed layouts need separate moves')
            plans={}
            for j,k in enumerate(SITES):
                v=[Operation(x.axis,min(x.mode,4) if x.mode!=5 else 0,x.shift,x.m,d,x.row,x.col,x.coeff)
                   for t,d in calls for x in [t[j]]]
                plans[k]=(Operation*len(v))(*v)
            need(anchors(self._mats)==self._sha,'external mutation')
            before=tick()
            report={}
            for write in (0,1):
                for k,q in self._mats.items():
                    info=(c.c_int64*3)()
                    rc=self._call(q.ctypes.data,H,len(calls),plans[k],write,info)
                    need(rc==0,'preflight or commit failed at '+str(k)+' code '+str(rc))
                    if write:
                        need(report[k]==list(info),'check/write mismatch')
                    else:report[k]=list(info)
                if not write:checked=tick()
            done=tick()
            digest=anchors(self._mats)
            self._sha=digest
            self._stack=want
            return dict(sha=digest,ops=len(calls),in_ns=before-start,pre_ns=checked-before,
                        write_ns=done-checked,check_ns=tick()-done,counts=report)
