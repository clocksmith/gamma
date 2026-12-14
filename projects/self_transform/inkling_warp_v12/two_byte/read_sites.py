"""Load original target words directly into one contiguous allocation. No FP32 site tensor."""
from __future__ import annotations
import hashlib,json,sys,textwrap,time
from pathlib import Path
import numpy as np
import torch as t
from product import H,W,SITES,require,sha,get_lib,dot,models
import backprop as bp
import peft_session as ps
from run_policy import PolicyStream

HERE=Path(__file__).parent.resolve()
PIN='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
MODEL_SOURCE='ca872b7a86999acb4a386666b6c2273f517d0da3ad20b7f8246ea6dd742a8ecf'
CHECKPOINT='db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b'
TARGET={f'model.layers.{i}.'+bp.O:j for j,i in enumerate(SITES)}
now=time.perf_counter


def spans(desc):return desc.get('spans',[desc])
def shard(q):return q.get('shardIndex',q.get('shard'))


def sources(meta):
    # The unchanged loader maps some full shards for the packed experts.
    # No such mapping may include any target data.
    records=meta['tensors']
    reserved={shard(q) for k in TARGET for q in spans(records[k])}
    for k,m in records.items():
        if k in TARGET:
            require(m['dtype']=='BF16' and m['shape']==[H,W] and m['size']==2*H*W,'BF16 source')
        if any(shard(q) in reserved for q in spans(m)):
            require(m['dtype']=='BF16','alias risk')
    return sorted(reserved)


def read_slot(folder,catalog,k,x):
    data=catalog['tensors'][k]
    view=memoryview(x[TARGET[k]]).cast('B')
    cursor=0
    for q in spans(data):
        n=q['size']
        with (folder/catalog['shards'][shard(q)]['filename']).open('rb',buffering=0) as stream:
            stream.seek(q['offset'])
            require(stream.readinto(view[cursor:cursor+n])==n,'input bytes')
        cursor+=n
    require(cursor==len(view),'complete source')


def constructor(api,arr):
    """All nontarget loading, including its existing memory guards, is unchanged."""
    source=api.src
    start=source.index('    def __init__(self, path):',source.index('class Model:'))
    body=source[start:source.index('    def moe(',start)]
    marker='        for key, meta in m["tensors"].items():'
    require(body.count(marker)==1,'version')
    body=body.replace(marker,marker+"""
            if key in _targets:
                _read_slot(path,m,key,_live)
                continue""")
    env=dict(vars(api),_read_slot=read_slot,_live=arr,_targets=TARGET)
    exec(compile(textwrap.dedent(body),'single-resident-load','exec'),env)
    return env['__init__']


def verify_target(m,live):
    require(len(m.d)==819 and not set(m.d)&set(TARGET),'unexpected tensor copy')
    require(all(bp.O not in m.layers[k] for k in SITES),'shadow projection')
    require(live.dtype=='<u2' and live.shape==(3,H,W) and live.nbytes==42467328 and
            live.flags.c_contiguous and live.flags.owndata,'live allocation')


def original(m,live):
    """Compute the old 822-tensor digest from 819 tensors and a tile at a time.
    Use the exposed BF16 bytes only after an exact return. Never reopen a file.
    """
    verify_target(m,live)
    hashes={k:sha(v.reshape(-1).view(t.uint8).numpy()) for k,v in m.d.items()}
    non=ps_digest(hashes)
    scratch=np.empty((32,W),dtype='<u4')
    for name,i in TARGET.items():
        h=hashlib.sha256()
        for r in range(0,H,len(scratch)):
            np.left_shift(live[i,r:r+len(scratch)],16,dtype='<u4',out=scratch)
            h.update(memoryview(scratch).cast('B'))
        hashes[name]=h.hexdigest()
    scratch.fill(0)
    require(len(hashes)==822 and ps_digest(hashes)==CHECKPOINT,'checkpoint stamp')
    return dict(full=CHECKPOINT,others=non,tiles=scratch.nbytes,live=[sha(x) for x in live])


def ps_digest(obj):
    return hashlib.sha256(json.dumps(obj,separators=(',',':'),sort_keys=True).encode()).hexdigest()


class Projection:
    def __init__(self,m,live):
        verify_target(m,live)
        self.m=m
        self.words=live
        self.address=live.ctypes.data
        self.lib=get_lib()
        self.calls=[]
        self.overlays=[]
        self.half=False
        self.pairs={}
        self.library=False
        self.trace=[]
        self.packed=0
        self.work=0
        self.busy=False
        self.factors=()

    @property
    def active(self):return self.half or bool(self.pairs)

    def activate(self,half=False,factors=(),library=False):
        require(not self.busy and not hasattr(self.m,'history') and self.m.conv is None and
                self.m.dist is None and not self.overlays and not self.m.active,'history busy')
        require(type(half) is bool and not (half and factors) and not (library and not factors),'mode')
        pairs,packed=models(factors)
        self.half=half
        self.pairs=pairs
        self.factors=tuple(factors)
        self.packed=packed
        self.library=library

    def read(self,x,i,name):
        if name!=bp.O or i not in SITES:return x@self.m.layers[i][name].T
        require(not self.overlays and not self.m.active and self.busy and not x.requires_grad and
                x.device.type=='cpu' and x.dtype==t.float32 and self.address==self.words.ctypes.data,'read')
        self.calls.append(i)
        start=now()
        pair=self.pairs.get(i)
        q=x.contiguous()
        extra=q.nbytes if q.data_ptr()!=x.data_ptr() else 0
        y=t.from_numpy(dot(self.lib,self.words[SITES.index(i)],self.half,q.numpy(),
                 None if self.library else pair))
        if pair is not None:
            r=pair[0].shape[0]
            extra+=4*len(x)*r
            if self.library:
                a,b=map(t.from_numpy,pair)
                y.addmm_(x@a.T,b.T)
        self.work=max(self.work,extra)
        self.trace.append((i,len(x),now()-start))
        return y

    def verify(self):
        require(tuple(self.calls)==bp.TRACE,'recurrent visits')
        return dict(taps=self.calls.copy())

    def stats(self):
        require(not self.busy and len(self.trace)%7==0,'pending visits')
        steps=len(self.trace)//7
        for j in range(0,len(self.trace),7):
            group=self.trace[j:j+7]
            require(len({x[1] for x in group})==1 and tuple(x[0] for x in group)==bp.TRACE,'traces')
        report=dict(steps=steps,calls=len(self.trace),nodes=sum(x[1] for x in self.trace[::7]),
                    seconds=sum(x[2] for x in self.trace),scratch=self.work,packed=self.packed)
        self.trace.clear()
        self.work=0
        return report


class Stream(PolicyStream):
    def set(self,overlays,increment):
        require(not self.public and not overlays and not self.read.busy,'mixed controls')
        super().set(overlays,increment)
        self.read.busy=True

    def clear(self):
        super().clear()
        self.read.busy=False


def boot(root,api):
    start=now()
    require(sha(np.fromfile(api.__file__,'u1'))==MODEL_SOURCE and sys.byteorder=='little','engine source')
    blob=(root/'manifest.json').read_bytes()
    require(hashlib.sha256(blob).hexdigest()==PIN,'checkpoint manifest')
    unmapped=sources(json.loads(blob))
    live=np.empty((3,H,W),'<u2')
    bounded=type('Bounded',(ps.install(api),),{'__init__':constructor(api,live)})
    m=bounded(root)
    verify_target(m,live)
    m.head=m.d['lm_head.weight'][[146946,145914]].half().float()
    m.active=[]
    m.dist=m.conv=None
    m.attention=Projection(m,live)
    elapsed=now()-start
    witness=original(m,live)
    p=Stream(m,api,m.attention)
    load=dict(startup_s=elapsed,digest_s=now()-start-elapsed,mapped=m.mapped,
              projection_bytes=live.nbytes,unmapped=unmapped,other_count=len(m.d),**witness)
    return p,load
