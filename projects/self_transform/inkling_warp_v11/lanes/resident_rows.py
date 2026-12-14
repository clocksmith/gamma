"""Operate on live words. No matrix copy on a transition. Serialize inference and updates."""
from contract import *
import threading,ctypes,time
now=time.perf_counter_ns
P=ctypes.c_void_p
I=ctypes.c_int
U=ctypes.c_uint

def library(filename):
    c=ctypes.CDLL(str(Path(filename).resolve()))
    c.update.argtypes=[P,P,I,U,U,P]
    c.update.restype=None
    c.readout.argtypes=[P,P,I,I,P,P,P,P]
    c.readout.restype=I
    return c

def ptr(array):
    return None if array is None else array.ctypes.data
def payload(raw):
    return None if raw is None else np.frombuffer(raw,dtype='u1',offset=64)

def coefficients(lib,head,ids,kind,which,blob=None,extract=False):
    y=np.empty((K,D),'<f4')
    out=np.empty(CODE_BYTES,'u1') if extract else None
    k=KINDS.index(kind) if kind in KINDS else 2
    b=payload(blob)
    check(lib.readout(ptr(head),ptr(ids),k,which,ptr(b),ptr(F.BANK),ptr(y),ptr(out))==0,'invalid code')
    return y,out

class Resident:
    def __init__(self,lib,w,layout,meta,rows):
        check(layout in KINDS,'bad mode')
        check(type(w)==np.ndarray and w.ndim==2 and w.shape[1]==D and
              w.dtype==np.dtype('<u2') and w.flags.c_contiguous and w.flags.writeable and w.flags.aligned,'shape')
        check(rows.dtype==np.int32 and rows.flags.c_contiguous and rows.shape==(K,) and len(set(rows))==K
              and min(rows)>=0 and max(rows)<len(w),'ids')
        self.w=w
        self.layout=layout
        self.ids=rows.copy()
        self.lock=threading.Lock()
        self.lib=lib
        self.kind=KINDS.index(layout)
        self.m=0
        self.ref=tuple(meta['states'][layout])
        self.pins=tuple(meta['packets'])
        check(len(set(self.ref))==8 and len(self.pins)==3,'pins')
        for i in self.ids:check(np.all((w[i]&0x7000)==0x3000),'out of range')
        check(self.hash()==self.ref[0],'base mismatch')

    def hash(self):
        return F.digest(self.w,self.ids)

    def _change(self,k,install,source):
        with self.lock:
            start=now()
            check(type(k)is int and k in (A,B,C),'invalid slot')
            check(bool(self.m&(1<<k))!=install,'presence')
            dest=self.m^(1<<k)
            if install:
                packet=source.read_bytes()
                validate(k,packet,self.pins[k])
                b=payload(packet)
            else:
                b=None
            ready=now()
            check(self.hash()==self.ref[self.m],'bad active state')
            pre=now()
            self.lib.update(ptr(self.w),ptr(self.ids),self.kind,self.m,k,ptr(b))
            self.m=dest
            written=now()
            stamp=self.hash()
            check(stamp==self.ref[dest],'bad destination')
            stop=now()
            return dict(packet_ns=ready-start,source_ns=pre-ready,write_ns=written-pre,
                        after_ns=stop-written,total_ns=stop-start,sha=stamp,active=dest,slot=k,install=install)

    def install(self,k,source):return self._change(k,True,source)
    def remove(self,k):return self._change(k,False,None)

    def read(self,k,extract=False):
        with self.lock:
            check(type(k)is int and ((k==-1 and self.m==0) or
                  (k in (A,B,C) and self.m&(1<<k))),'inactive readout')
            # The serving owner admits changes only through _change. Its authenticated
            # destination is the readout precondition. No rehash on each read.
            return coefficients(self.lib,self.w,self.ids,self.layout if self.m else 'lanes',k,extract=extract)
