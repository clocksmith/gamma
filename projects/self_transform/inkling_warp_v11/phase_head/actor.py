"""Exclusive-write live switch for native rows. No access to a saved packet during recovery."""
import ctypes as C
import hashlib
import os
import sys
import time
from functools import lru_cache

import numpy as np
from shell import need,WIDTH,TOP
from turns import NATIVE,perms,body_of,wrap,sha,SLOTS


@lru_cache(None)
def method():
    need(sys.byteorder=='little')
    c=C.CDLL(os.environ['ORBIT_LIB']).native_row
    c.argtypes=[C.c_int]*3+[C.c_void_p]*6
    c.restype=C.c_int
    return c


def rows_hash(words,ids):
    h=hashlib.sha256()
    for r in ids:
        h.update(words[r])
    return h.hexdigest()


def valid(words,ids):
    need(len(ids)==len(set(ids)) and 1<=len(ids)<=64 and min(ids)>=0 and max(ids)<len(words))
    need(isinstance(words,np.ndarray) and words.ndim==2 and words.shape[1]==WIDTH and
         words.dtype==np.uint16 and words.flags.writeable and words.flags.c_contiguous and
         words.flags.aligned and words.strides[0]==2*WIDTH)


class Actor:
    def __init__(self,words,ids,orbit,active=None):
        valid(words,ids)
        need(orbit.bits==22 and orbit.top==TOP and orbit.pref.shape==(TOP+1,) and
             orbit.pref.dtype==np.uint32 and orbit.pref.flags.c_contiguous and not orbit.pref.flags.writeable)
        need(active is None or active in NATIVE)
        self.words=words
        self.ids=tuple(ids)
        self.active=active
        m,s=perms()
        self.fixed=(orbit.pref,m,s)
        self.ptrs=tuple(x.ctypes.data for x in self.fixed)

    def transition(self,name,incoming=None,write=False):
        # This low-level routine is private to run(). An incoming payload
        # already passed binding checks. A recovered one is output, never input.
        rev=incoming is None
        args=self.ptrs
        digest=hashlib.sha256()
        n=len(self.ids)
        fresh=np.empty(WIDTH,'<u2')
        mask=np.zeros((n,SLOTS),'u1') if rev else incoming
        if not rev:
            need(mask.shape==(n,SLOTS) and not mask.flags.writeable and mask.dtype==np.uint8
                 and mask.flags.c_contiguous)
        fn=method()
        mode=NATIVE.index(name)
        for j,idx in enumerate(self.ids):
            src=self.words[idx]
            result=fn(mode,int(rev),j,src.ctypes.data,fresh.ctypes.data,mask[j].ctypes.data,*args)
            need(result>0,'row '+str(j)+' rejected '+str(result))
            digest.update(fresh)
            if write:
                src[:]=fresh
        new=digest.hexdigest()
        recovered=wrap(new,self.ids,name,mask.tobytes()) if rev else None
        return new,recovered

    def run(self,name,original,code_hash,active_hash,wire=None):
        # Three expected hashes are integrity checks only. transition() reads none
        # of them and reconstructs the packet header from the restored row hash.
        before=time.perf_counter_ns()
        need(name in NATIVE)
        install=wire is not None
        need((self.active is None if install else self.active==name),'wrong source')
        src,dst=(original,active_hash) if install else (active_hash,original)
        need(rows_hash(self.words,self.ids)==src,'source pin')
        if install:
            mask=body_of(original,self.ids,name,wire)
            need(sha(wire)==code_hash,'packet pin')
        else:
            mask=None
        planned,recovered=self.transition(name,mask)
        need(planned==dst and (install or sha(recovered)==code_hash),'failed preflight')
        del recovered
        stage=time.perf_counter_ns()
        result,decoded=self.transition(name,mask,write=True)
        post=time.perf_counter_ns()
        need(result==dst==rows_hash(self.words,self.ids) and (install or sha(decoded)==code_hash),'commit')
        self.active=name if install else None
        end=time.perf_counter_ns()
        return decoded,dict(family=name,install=install,from_sha=src,to_sha=dst,
                            program=code_hash,recovered=None if install else sha(decoded),
                            preflight_ns=stage-before,commit_ns=post-stage,check_ns=end-post,total_ns=end-before)
