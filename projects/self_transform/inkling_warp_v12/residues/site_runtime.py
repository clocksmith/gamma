"""One exclusive writer. Separate pass over all three sites before any commit."""
from __future__ import annotations
import os,ctypes as c,hashlib,threading
from pathlib import Path
import program12 as lib
from program12 import require
import group_ops as g
import merge12 as inc
import numpy as np


class Sites:
    def __init__(self,arrays,mode):
        self.core=c.CDLL(os.environ['SMALL'])
        I=c.c_int
        P=c.c_void_p
        self.gs=self.core.residue_gs
        self.add=self.core.residue_inc
        self.gs.argtypes=(P,I,I,I,c.POINTER(lib._Op),I,P)
        self.add.argtypes=(P,I,I,I,P,P,I,I,I,P)
        self.gs.restype=self.add.restype=I
        require(tuple(sorted(arrays))==g.SITES and type(mode)==int and 0<=mode<=3,'sites')
        self.data=dict(arrays)
        self.layout=self.spans()
        self.style=mode
        self.lock=threading.Lock()
        self.origin=lib.anchors(self.data)
        self.current=self.origin
        self.stack=()
        self.good=True

    def spans(self):
        touched=[]
        for k in g.SITES:
            x=self.data[k]
            require(x.ndim==2 and x.shape[1]==lib.W and 0<len(x)<=lib.H and
                    x.dtype==np.float32 and x.flags.c_contiguous and
                    x.flags.aligned and x.flags.writeable,'storage')
            touched.append((x.ctypes.data,x.ctypes.data+x.nbytes))
        positions=sorted(touched)
        require(all(u<=v for (_,u),(v,_) in zip(positions,positions[1:])),'alias')
        return touched

    def gs_call(self,plan,commit):
        out={}
        for k,x in self.data.items():
            log=(c.c_int64*5)()
            p=plan[k]
            ok=self.gs(x.ctypes.data,len(x),self.style,len(p.operations),p.operations,commit,log)
            require(ok==0,'scalar ABI')
            out[str(k)]=list(log)
        return out

    def add_call(self,plan,commit):
        sign,axis,book=plan
        out={}
        for k,x in self.data.items():
            idx,values=book[k]
            log=(c.c_int64*5)()
            ok=self.add(x.ctypes.data,len(x),self.style,len(values),idx.ctypes.data,values.ctypes.data,axis,
                        sign,commit,log)
            require(ok==0,'additive ABI')
            out[str(k)]=list(log)
        return out

    def move(self,target):
        with self.lock:
            require(self.good and self.layout==self.spans() and self.current==lib.anchors(self.data),'writer')
            require(type(target)==tuple and all(type(v)==bytes for v in target)
                    and len(set(target))==len(target)<=3 and target!=self.stack,'programs')
            if any(b[:4] in (inc.U_MAGIC,inc.Q_MAGIC) for b in target+self.stack):
                require(len(target)+len(self.stack)==1,'single merge')
                paired,book=inc.decode((target or self.stack)[0])
                mutate=self.add_call
                plan=(1 if target else -1,int(paired),book)
                memory=sum(x.nbytes+y.nbytes for x,y in book.values())
                operations=1
            else:
                old=self.stack
                i=0
                while i<min(len(old),len(target)) and old[i]==target[i]:i+=1
                instructions={k:[] for k in self.data}
                for sequence,sign in ((reversed(old[i:]),-1),(target[i:],1)):
                    for packet in sequence:
                        for step in g.decode(packet):instructions[step.site].append((step,sign))
                plan={i:lib.Program(q) for i,q in instructions.items()}
                mutate=self.gs_call
                memory=sum(p.nbytes for p in plan.values())
                operations=len(plan[11].operations)
            pre=mutate(plan,0)
            if any(a or b for a,b,*rest in pre.values()):raise OverflowError(pre)
            self.good=False
            final=mutate(plan,1)
            require(pre==final,'broken preflight')
            self.current=lib.anchors(self.data)
            require(target or self.current==self.origin,'inverse')
            self.stack=target
            self.good=True
            return dict(site=final,total=[sum(r) for r in zip(*final.values())],sha=self.current,
                        parameters=memory,operations=operations)
