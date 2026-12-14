"""Registration is local, path-dependent and inseparable from a concrete base."""
from pathlib import Path
from types import MappingProxyType
import ctypes as c
import os
import numpy as np
from program12 import require as need,Program,anchors
import group_ops as gs
from checked import CLOCK,Checked,independent_tree,flat_program
from site_runtime import Sites
import merge12


def entry(seq):
    need(isinstance(seq,(tuple,list)) and all(type(v)==bytes for v in seq),'immutable packet sequence')
    need(len(set(seq))==len(seq)<=3,'stack')
    return tuple(seq)


class Fine(Checked):
    """Exclusive owner. Registered input and output paths share a known-safe prefix."""
    def __init__(self,data,stacks,both=False):
        path=Path(os.environ['SMALL']).resolve()
        start=CLOCK()
        need(tuple(sorted(data))==gs.SITES,'sites')
        ref=Sites(data,3)
        root=independent_tree(data)
        valid={():root}
        self.images={():ref.origin}
        self.refused={}
        for choice in stacks:
            item=entry(choice)
            index=flat_program(item)
            if index in valid:continue
            try:ref.move(item)
            except OverflowError as e:
                need(ref.good and ref.current==anchors(data)==ref.origin and not ref.stack,'partial write')
                self.refused[index]=e.args[0]
                continue
            try:
                valid[index]=independent_tree(data)
                self.images[index]=ref.current
            finally:ref.move(())
            need(ref.current==ref.origin,'reference rollback')
        pre=CLOCK()
        super().__init__(data,path,{():root},both,small=len(data[11])<2304)
        self.roots=MappingProxyType(valid)
        self.images=MappingProxyType(self.images)
        self.refused=MappingProxyType(self.refused)
        api=c.CDLL(str(path))
        kernel=api.covered_write
        kernel.argtypes=self.write.argtypes
        kernel.restype=c.c_int
        self.write=kernel
        self.add=api.covered_add
        self.add.argtypes=[c.c_void_p,c.c_int,c.c_int,c.c_void_p,c.c_void_p,c.c_int,c.c_int,c.c_void_p]
        self.add.restype=c.c_int
        self.register_ns=pre-start
        self.open_ns=CLOCK()-pre

    def move(self,choice):
        with self.lock:
            start=CLOCK()
            new=entry(choice)
            old=self.active
            need(self.healthy and new!=old,'inactive')
            need(self.ref._spans==tuple((k,x.ctypes.data,x.shape,x.dtype) for k,x in sorted(self.arrays.items()))
                 and all(x.flags.writeable and x.flags.c_contiguous for x in self.arrays.values()),'spans')
            index=flat_program(new)
            if index in self.refused:raise OverflowError(self.refused[index])
            need(index in self.roots,'not registered')
            verified=CLOCK()
            additive=any(v[:4] in (merge12.U_MAGIC,merge12.Q_MAGIC) for v in new+old)
            if additive:
                need(len(new)+len(old)==1,'only at root')
                paired,tables=merge12.decode((new or old)[0])
                sign=1 if new else -1
                need(all(x.dtype==np.uint8 and v.dtype==np.int16 and (x<len(v)).all()
                         for x,v in tables.values()),'additive table')
                params=sum(x.nbytes+v.nbytes for x,v in tables.values())
                n=1
            else:
                common=0
                while common<len(new) and common<len(old) and new[common]==old[common]:common+=1
                orders={k:[] for k in gs.SITES}
                for seq,sign in ((reversed(old[common:]),-1),(new[common:],1)):
                    for p in seq:
                        for op in gs.decode(p):orders[op.site].append((op,sign))
                terms={k:Program(v) for k,v in orders.items()}
                params=sum(x.nbytes for x in terms.values())
                n=len(orders[11])
            ready=CLOCK()
            if self.full and self.check()!=self.sha:
                self.healthy=False
                raise RuntimeError('mismatched source')
            checked=CLOCK()
            self.healthy=False
            for k,mat in self.arrays.items():
                dst=self.parts[k].ctypes.data
                if additive:
                    idx,vals=tables[k]
                    rc=self.add(mat.ctypes.data,len(mat),len(vals),idx.ctypes.data,vals.ctypes.data,
                                int(paired),sign,dst)
                else:rc=self.write(mat.ctypes.data,len(mat),n,terms[k].operations,dst)
                need(rc==0,'incomplete commit')
            written=CLOCK()
            out=self.collect()
            need(out==self.roots[index],'destination mismatch')
            self.active=new
            self.sha=out
            self.healthy=True
            return dict(digest=out,stack=len(old),next=len(new),encoded=sum(map(len,new)),operations=n,
                 params=params,lookup_ns=verified-start,prepare_ns=ready-verified,input_ns=checked-ready,
                 write_and_leaf_ns=written-checked,total_ns=CLOCK()-start)
