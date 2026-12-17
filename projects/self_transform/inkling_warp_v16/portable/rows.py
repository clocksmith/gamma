"""Reversible edits of one BF16 output row. No weight backups in a portable file."""
from dataclasses import dataclass
from hashlib import sha256
import struct

import numpy as np

D=2304
BLOCK=64
MODEL='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
TINY='38afa231a4b28ac07e0942c6c9b51da12ad6178cad83a9226ec7b7f720cdf593'
YES=155156
NO=150166
HEADER=struct.Struct('<4sBBHI32s32s32s32s32s32s')
NATIVE,EXACT,EXTERNAL=1,2,3
MODES=(NATIVE,EXACT,EXTERNAL)


def check(ok):
    if not ok:raise ValueError('Incompatible transform or unsafe row transition')


def digest(x):
    return sha256(x).digest()


def floats(a):
    return (np.asarray(a,dtype='<u4')<<16).view('<f4')


def words(a):
    x=np.asarray(a,dtype='<f4')
    check(np.isfinite(x).all())
    u=x.view('<u4')
    r=((u+0x7fff+((u>>16)&1))>>16).astype('<u2')
    check(((r&0x7f80)!=0x7f80).all())
    return r


def asset(buf):
    check(len(buf)==6*D and digest(buf).hex()==TINY)
    norm,no,yes=np.frombuffer(buf,dtype='<u2').reshape(3,D)
    return floats(norm).astype('f8'),no,yes


def shift(src,delta,sign):
    # Code zero must preserve even minus zero. The other candidates are checked below.
    x=words(floats(src)+sign*delta)
    return np.where(delta==0,src,x).astype('<u2',copy=False)


def pack(codes,bits):
    check(codes.shape==(D,) and codes.dtype.kind=='i')
    check(bits in (4,8) and np.abs(codes.astype('i4')).max()<2**(bits-1))
    raw=codes.astype('u1')
    if bits==4:raw=(raw[::2]&15)|(raw[1::2]<<4)
    return raw.tobytes()


def unpack(raw,bits):
    check(bits in (4,8) and len(raw)==D*bits//8)
    s=np.frombuffer(raw,'u1')
    if bits==4:s=np.stack((s&15,s>>4),axis=1).reshape(-1)
    n=s.astype('i2')
    n[n>=2**(bits-1)]-=2**bits
    check(n.min()>-2**(bits-1))
    return n


def encoding(e,q,bits):
    check(e.shape==(D//BLOCK,) and e.dtype.kind=='i' and e.min()>=-60 and e.max()<=10)
    return e.astype('i1').tobytes()+pack(q,bits)


def expand(payload,bits):
    e=np.frombuffer(payload[:D//BLOCK],dtype='i1')
    check(len(e)==D//BLOCK and e.min()>=-60 and e.max()<=10)
    q=unpack(payload[D//BLOCK:],bits)
    return np.ldexp(q.astype('<f4'),e.repeat(BLOCK).astype('i4'))


def target(source,field,mode,bits,sign):
    if mode==EXACT:
        return source^np.frombuffer(field,dtype='<u2')
    delta=expand(field,bits)
    if mode==EXTERNAL:
        check(sign==1)
        return floats(source)+delta
    check(mode==NATIVE)
    return shift(source,delta,sign)


def width(mode,bits):
    check(mode in MODES and ((bits==16) if mode==EXACT else bits in (4,8)))
    return 2*D if mode==EXACT else D//BLOCK+D*bits//8


def build(yes,job,profile,mode,bits,fields):
    check(yes.dtype=='<u2' and yes.shape==(D,) and len(fields)==2)
    check(all(len(x)==width(mode,bits) for x in fields))
    results=[target(yes,v,mode,bits,1) for v in fields]
    for j,res in enumerate(results):
        check(np.isfinite(res if mode==EXTERNAL else floats(res)).all())
        if mode!=EXTERNAL:
            check(digest(target(res,fields[j],mode,bits,-1))==digest(yes))
    h=HEADER.pack(b'STR1',mode,bits,D,YES,bytes.fromhex(MODEL),bytes.fromhex(job),
                  bytes.fromhex(profile),digest(yes),*map(digest,results))
    content=h+b''.join(fields)
    return content+digest(content)


@dataclass(frozen=True)
class Program:
    mode:int
    bits:int
    start:bytes
    finish:tuple
    fields:tuple
    approved:bytes

    def apply(self,row,j,reverse=False):
        check(j in (0,1) and row.dtype=='<u2' and row.shape==(D,) and row.flags.c_contiguous)
        src,dst=(self.finish[j],self.start) if reverse else (self.start,self.finish[j])
        check(digest(row)==src)
        out=target(row,self.fields[j],self.mode,self.bits,-1 if reverse else 1)
        check(digest(out)==dst)
        if self.mode==EXTERNAL:
            return out
        # Preflight the inverse before writing the only mutable row.
        trial=target(out,self.fields[j],self.mode,self.bits,1 if reverse else -1)
        check(digest(trial)==src)
        row[:]=out
        return None


def authorize(data,job,profile,pin,source):
    check(type(data)==bytes and HEADER.size+32<len(data)<=2**14)
    check(digest(data)==pin and digest(data[:-32])==data[-32:])
    magic,mode,bits,d,token,m,k,p,h,left,right=HEADER.unpack_from(data)
    check((magic,d,token,m.hex(),k.hex(),p.hex())==(b'STR1',D,YES,MODEL,job,profile))
    check(h==digest(source) and source.shape==(D,) and source.dtype=='<u2')
    size=width(mode,bits)
    check(len(data)==HEADER.size+2*size+32)
    pieces=tuple(data[HEADER.size+i*size:HEADER.size+(i+1)*size] for i in range(2))
    # Both questions are validated before returning a handle for either.
    check(build(source,job,profile,mode,bits,pieces)==data)
    return Program(mode,bits,h,(left,right),pieces,pin)
