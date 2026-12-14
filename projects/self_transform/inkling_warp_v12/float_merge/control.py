"""Ordinary merge, nearest-source subtraction, and a packed preimage list index."""
from __future__ import annotations
import ctypes as c
import hashlib,json,os,math,struct
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
HEIGHT,WIDTH = 2304,3072
SITES = (11,17,23)
TAGS = 'HCVD'
PACKETS = ['generation/functions-run/rank4.bin', 'workflows/policies-run/A/rank4.bin',
           'workflows/policies-run/B/rank4.bin', 'decisions/decisions-run/rank4.bin']
BOUND = 0x3f80  # 1.0 in BF16
BF = np.concatenate((np.arange(0x8000+BOUND,0x7fff,-1,dtype=np.uint32),
                     np.arange(BOUND+1,dtype=np.uint32)))<<16
ALPHABET = BF.view('<f4')


def check(ok,msg):
    if not ok:raise ValueError(msg)


def decode_packet(raw):
    magic,version,r,byte,model = struct.unpack_from('<4sBBH8s',raw)
    check((magic,version,byte,model)==(b'LR12',1,0,bytes.fromhex('ddc09c8c476cdecd')) and r==4,'LR12')
    check(len(raw)==64512*r+48 and hashlib.sha256(raw[:-32]).digest()==raw[-32:],'digest')
    a = np.frombuffer(raw,'<f4',count=(len(raw)-48)//4,offset=16)
    check(np.isfinite(a).all(),'factors')
    return {k:(x[:WIDTH*r].reshape(r,WIDTH),x[WIDTH*r:].reshape(HEIGHT,r))
            for k,x in zip(SITES,a.reshape((3,-1)),strict=True)}


def catalogue():
    text = (HERE/'PLAN.md').read_text()
    out = {}
    for name,file in zip(TAGS,PACKETS,strict=True):
        raw = (HERE.parent/file).read_bytes()
        check('| '+name+' | '+file+' | '+hashlib.sha256(raw).hexdigest()+' |' in text,'packet lock')
        out[name] = decode_packet(raw)
    return out


def product(pair,lo,hi):
    a,b = pair
    d = np.zeros((hi-lo,WIDTH),'<f4')
    for j in range(a.shape[0]):
        d += b[lo:hi,j:j+1]*a[j]
    return d


def alphabet(x):
    if x.dtype!='<f4':return False
    bits = x.view('<u4')
    return (bits&65535).max()==0 and (bits&0x7fffffff).max()<=0x3f800000


def nearest(x):
    """Round by measuring the low bit distance to nearby BF16 words."""
    bits = x.view('<u4')
    hi = bits>>16
    low = bits&65535
    upper = (low>32768)|((low==32768)&((hi&1)>0))
    return ((hi+upper)<<16).view('<f4')


def forward(x,d):
    return np.where(d==0,x,x+d)


def rank(x):
    b = x.view('<u4')
    return np.where((b>>31)==1,~b,b^0x80000000)


def edge(y,d,right):
    lo = np.zeros(len(y),np.int32)
    hi = lo+len(BF)
    z = rank(y)
    while (lo<hi).any():
        mid = (lo+hi)//2
        active = lo<hi
        w = rank(forward(ALPHABET[np.where(active,mid,0)],d))
        take = (w<=z if right else w<z)&active
        lo = np.where(take,mid+1,lo)
        hi = np.where(take,hi,mid)
    return lo


def lists(y,d):
    # A collision implies at least one source with magnitude below T. For
    # those sources the observed subtraction has magnitude at most T.
    e = np.maximum((d.view('<u4')>>23)&255,63)
    bound = ((e-13)<<23).view('<f4')
    i = np.flatnonzero((np.abs(y-d)<=bound)&(d!=0))
    if not len(i):return i,i,i
    v = y.reshape(-1)[i]
    delta = d.reshape(-1)[i]
    a = edge(v,delta,False)
    b = edge(v,delta,True)
    check(np.all(b>a),'empty preimage')
    return i,a,b


class Bits:
    """Little-endian index bits concatenated over tiles, no spare bits between words."""
    def __init__(self):
        self.data = bytearray()
        self.used = 0
        self.entries = 0
        self.largest = 0

    def pack(self,x,y,d):
        ix,lo,hi = lists(y,d)
        old = self.used
        for j,l,h in zip(ix,lo,hi,strict=True):
            n = int(h-l)
            if n==1:continue
            self.entries += 1
            self.largest = max(self.largest,n)
            hit = np.flatnonzero(BF[l:h]==x.view('<u4').flat[j])
            check(len(hit)==1,'actual word not in preimage')
            p = int(hit[0])
            for k in range((n-1).bit_length()):
                if self.used%8==0:self.data.append(0)
                self.data[-1] |= ((p>>k)&1)<<(self.used%8)
                self.used += 1
        return old


def restore(y,d,data,offset):
    """No original word or address list is an argument."""
    out = np.where(d==0,y,nearest(y-d))
    ix,lo,hi = lists(y,d)
    for j,l,h in zip(ix,lo,hi,strict=True):
        n = int(h-l)
        p = 0
        for k in range((n-1).bit_length()):
            check(offset//8<len(data),'missing index')
            p |= ((data[offset//8]>>(offset%8))&1)<<k
            offset += 1
        check(p<n,'malformed index')
        out.flat[j] = ALPHABET[l+p]
    return out,offset


def native():
    dll = c.CDLL(os.environ['LIB_MERGE'])
    buf = np.ctypeslib.ndpointer(dtype='<f4',flags='C_CONTIGUOUS,ALIGNED')
    for f in (dll.complete,dll.change):
        f.argtypes = [buf,buf,buf,c.c_size_t]
        f.restype = c.c_int
    dll.accepts.argtypes = [c.c_float,c.c_float]
    dll.accepts.restype = c.c_int
    return dll


def move(api,x,old,new):
    check(x.flags.writeable and x.size==old.size==new.size and
          not np.shares_memory(x,old) and not np.shares_memory(x,new),'storage')
    code = api.change(x,old,new,x.size)
    check(code==0,'rejected index '+str(code))


def checksum(x):
    return hashlib.sha256(memoryview(x).cast('B')).hexdigest()
