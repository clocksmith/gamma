"""Attach the same three two-byte slots to a fixed, verified GS12 registry."""
from __future__ import annotations
from pathlib import Path
import time
import numpy as np
import writer as hw
from alternatives import controls

HERE=Path(__file__).resolve().parent
now=time.perf_counter_ns
need=hw.need
read=hw.holder.load


class Extra(hw.Owner):
    """Only the packet inputs differ in this second embedded register.
    Use the original owner's inverse, writer and digest methods throughout.
    """
    def __init__(self,api,w,report):
        need(w.flags.owndata and w.flags.c_contiguous,'owned')
        self.api,self.w,self.mode=api,w,2
        self.ptr=w.ctypes.data
        self.pos=None
        self.flat_ids,self.ids=hw.targets(report,2)
        self.side=self.offset=None
        self.count=0
        start=now()
        self.menu=hw.authorize(controls(),report['packets'])
        self.e=np.empty((3,2304),'i1')
        self.sine=np.empty((3,3,192),'<i2')
        self.leaves=np.empty((3,72,32),'u1')
        self.root=np.empty((4,32),'u1')
        ledger=np.empty((hw.LEAVES,3),'<u4')
        need(hw.flat(w)==self.flat_ids[hw.RAW],'source')
        raw=hw.holder.owner.reference(w,None)[:96]
        self.prepare_ns=now()-start
        start=now()
        rc=api.phase_check(w,self.mode,self.e,ledger,self.menu,self.sine)
        self.prove_ns=now()-start
        need(rc==0 and (ledger[:,0]>=ledger[:,1]).all() and hw.flat(w)==self.flat_ids[hw.RAW],
             ('preflight',rc))
        for i,k in enumerate(hw.holder.SITES):
            need(hw.digest(self.e[i]).hex()==report['sites'][k]['exponents'],'exponents')
        self.e.setflags(write=False)
        self.sine.setflags(write=False)
        self.args=(self.e,None,None,0,self.leaves,self.root)
        self.refs={hw.RAW:raw+self.aux()}
        self.pos=hw.RAW


def label(k):return '' if k<0 else hw.STATES[k] or '~'


class Attached:
    def __init__(self,reader,kind):
        self.name=kind
        self.reader=reader
        self.ready=False
        start=now()
        need(not reader.active and not reader.busy and not reader.owners,'exclusive owner')
        w=reader.words
        api=hw.native()
        need(not hasattr(api,'phase_test_row'),'live library')
        if kind=='controls':o=Extra(api,w,read(HERE/'controls.json'))
        else:
            need(kind in ('embedded','side'),'owner')
            o=hw.Owner(api,w,2 if kind=='embedded' else 1,read(HERE/'../integer_complex/destinations.json'))
        self.o=o
        o.check()
        self.state=''
        self.ready=True
        reader.owners[kind]=self
        self.record=dict(preparation_ns=o.prepare_ns,proof_ns=o.prove_ns,registration_ns=now()-start,
                         initial=o.refs[-1].hex(),lanes=api.phase_lanes(),threads=api.team())

    def move(self,k):
        start=now()
        reader=self.reader
        old=self.o.pos
        need(self.ready and not reader.active and not reader.busy and reader.owners=={self.name:self}
             and self.state==label(old),'unclaimed state')
        self.ready=False
        stamp=self.o.move(k)
        self.state=label(k)
        self.ready=True
        return dict(owner=self.name,ns=now()-start,source=old,target=k,digest=stamp.hex())

    def close(self):
        need(self.ready and not self.state and self.o.pos==hw.RAW and not self.reader.active,'release')
        self.o.check()
        self.ready=False
        del self.reader.owners[self.name]
        return dict(self.record,storage=self.o.bytes(),final=self.o.refs[-1].hex())


def stress(reg):
    out=[]
    for k in [0]+list(hw.SEQ)*10:
        out.append(reg.move(k))
    need(reg.state=='~','integer idle')
    return out
