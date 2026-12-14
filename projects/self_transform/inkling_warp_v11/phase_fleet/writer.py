"""Checked local writer. The active arrays never depend on a separate index."""
import ctypes as C
import numpy as np

import labels
from coords import I,P,lib,coord,require,words,LO,PILOT,HEAD,LIMIT,digest

lib.write4.argtypes=[I,P,P,P,P,I,P,P,P,P,P]
lib.write4.restype=I
MAGIC=b'FF04'


def width_table(colors):
    off,move=labels.shortest(colors)
    x=np.asarray(off,dtype='<u2')
    y=np.frombuffer(move,dtype='u1')
    require(x.flags.aligned and x.flags.c_contiguous and y.flags.c_contiguous and
            len(x)==171*16+1 and x[-1]==len(y),'choices')
    x.flags.writeable=False
    return x,y


class Writer:
    def __init__(self,raw,mode,mask):
        self.mode=mode
        self.public=raw
        self.mask=mask
        self.raw=labels.obtain(raw,mode,mask)
        self.prefix=labels.obtain(raw,3,1)
        self.front=width_table(self.prefix)
        self.table=self.front if self.raw==self.prefix else width_table(self.raw)
        self.workspace=sum(x.nbytes for x in self.front)+(0 if self.table is self.front else
                                                       sum(x.nbytes for x in self.table))

    def encode(self,y,places,origin,d,packet):
        words(y);words(origin)
        require(y.shape==origin.shape==d.shape and d.dtype==np.float64 and d.flags.c_contiguous and
               d.flags.aligned and PILOT<=len(packet)<=len(places)//4 and
               np.array_equal(coord(y),places) and places.dtype==np.uint32 and
               places.flags.c_contiguous and places.flags.aligned,'coordinates')
        z=y.copy()
        data=np.frombuffer(packet,'u1')
        result=lib.write4(y.size,z.ctypes.data,places.ctypes.data,origin.ctypes.data,d.ctypes.data,
              len(data),data.ctypes.data,*(t.ctypes.data for t in self.front+self.table))
        require(result==0,'transition '+str(result))
        return z

    def place(self,y,origin,d,i,j,source,identity,start,take,nbits,r):
        w=coord(y)
        require(0<=i<144 and 0<=j<48 and 0<=start<=start+take<=len(source)<=LIMIT and len(identity)==32
            and len(r)==(nbits+7)//8 and take+len(r)+PILOT<=len(w)//4,'location or capacity')
        front=HEAD.pack(MAGIC,i,j,self.mode,self.mask,len(source),start,take,nbits,identity,
                          digest(origin),bytes(32),bytes(8))[:88]
        body=source[start:start+take]+r
        packet=front+digest(front,LO[y],body)+bytes(13)+body
        return self.encode(y,w,origin,d,packet)
