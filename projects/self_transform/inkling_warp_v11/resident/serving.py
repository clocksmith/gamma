"""Single authoritative Q16 arrays, a bounded common conversion tile and physical additive edits."""
from pathlib import Path
import ctypes,time,textwrap,threading,weakref
import torch as t
import lattice as L
from precision import quantize
from train import decode
from lattice import need,sha
from schedule import SITES,MODES,GROUPS
from batches import WEIGHT
H,W,TILE=2304,3072,96
def now():return time.perf_counter_ns()

def native(path):
    fn=ctypes.CDLL(str(Path(path).resolve())).rank_move
    fn.argtypes=[ctypes.c_void_p]*4+[ctypes.c_int]*4
    fn.restype=ctypes.c_int
    return fn

def forward_class(api):
    src=api.src
    left=src.index('    def block(')
    right=src.index('    def hidden(',left)
    block=src[left:right]
    needle='''        attn=key@att("o_proj.linear.weight").T
        for params in self.active:
            if i in params:
                A,B=params[i]
                attn=attn+((key@A.T)@B.T)'''
    need(block.count(needle)==1,'graph mismatch')
    code=block.replace(needle,'''        if i in (17,23):
            attn=self.resident.read(key,i)
        else:
            attn=key@att("o_proj.linear.weight").T''')
    methods={}
    exec(compile(textwrap.dedent(code),'tile-forward','exec'),vars(api),methods)
    class Resident(api.Model):block=methods['block']
    return Resident

def joined(payload,live):
    if not live:return {}
    if len(live)==1:return payload[live]
    return {s:(t.cat([payload[k][s][0] for k in live],dim=0),
               t.cat([payload[k][s][1] for k in live],dim=1)) for s in SITES}

def unpack(raw,scales):
    out={}
    for s,r in L.decode(raw).items():
        need(isinstance(r,L.IntegerRank),'rank-four factors')
        # (u*v*mul/2^22)*row_scale is the pre-rounding update.
        out[s]=(r.v.float(),(r.u.double()*r.mul.double()*scales[s].double()*2.**-22).float())
    return out

class Serving:
    def __init__(self,m,reference,library):
        self.fn=native(library)
        self.refs={k:tuple(x['sha']) for k,x in reference['states'].items()}
        self.meta=reference['packets']
        self.q={};self.scale={}
        self.scratch=t.zeros(TILE,W)
        self.lock=threading.Lock()
        self.active=''
        self.mode=None
        self.on={}
        self.account=[]
        for i,s in enumerate(SITES):
            key=f'model.layers.{s}.'+WEIGHT
            source=m.layers[s][WEIGHT]
            need(source is m.d[key] and source.shape==(H,W),'original aliases')
            gone=weakref.ref(source)
            half=source.half()
            q,scale=quantize(half.float())
            need(sha(q,scale)==L.Q16[i] and q.is_contiguous(),'changed start')
            m.layers[s][WEIGHT]=m.d[key]=self.q[s]=q
            self.scale[s]=scale
            del source,half
            need(gone() is None,'clean matrix retained')
        self.m=m
        m.resident=self
        self.audit('')

    def hashes(self):return tuple(sha(self.q[s],self.scale[s]) for s in SITES)

    def audit(self,expected):
        for s in SITES:
            key=f'model.layers.{s}.'+WEIGHT
            need(self.m.d[key] is self.m.layers[s][WEIGHT] is self.q[s],'duplicate representation')
        shas=self.hashes()
        need(shas==self.refs[expected],'state mismatch')
        return shas

    def open(self,kind,folder,inputs):
        need(not self.active and not self.on and kind in MODES,'mode')
        self.mode=kind
        self.supply={}
        self.audit('')
        begin=now()
        for key,name in GROUPS.items():
            if kind=='float':
                self.supply[key]=decode(inputs/name/'svd_lora.f32',self.meta[key]['source_sha'])
            else:
                raw=(folder/(key+'.bin')).read_bytes()
                need(sha(raw)==self.meta[key]['packet_sha'] and len(raw)==43104,'packet')
                L.decode(raw)
                self.supply[key]=raw
        return now()-begin

    def close(self):
        need(self.active=='' and not self.on,'active menu')
        self.audit('')
        self.supply={}
        self.mode=None

    def mutate(self,payload,direction):
        need(direction in (-1,1),'direction')
        fields=L.decode(payload)
        args={}
        for s,x in fields.items():
            need(isinstance(x,L.IntegerRank),'wrong codec')
            q=self.q[s]
            vals=[q,x.mul,x.u,x.v]
            need([v.dtype for v in vals]==[t.int16,t.int32,t.int8,t.int8] and all(
                v.is_contiguous() and v.device.type=='cpu' for v in vals),'unsafe storage')
            need(q.shape==(H,W) and x.mul.shape==(4,) and x.u.shape==(H,4) and x.v.shape==(4,W),'invalid shapes')
            args[s]=[v.data_ptr() for v in vals]+[H,W,direction]
        # No writes before both checks. Factors are private copies decoded from immutable bytes.
        for s in SITES:
            if self.fn(*args[s],0):raise OverflowError('no commit')
        mid=now()
        for s in SITES:
            need(self.fn(*args[s],1)==0,'unexpected write-time failure')
        return mid

    def switch(self,origin,dest):
        with self.lock:
            start=now()
            need(self.mode in MODES and origin==self.active and dest in self.refs,'state identity')
            key,=sorted(set(origin)^set(dest))
            if self.mode=='merged':
                raw=self.supply[key]
                need(sha(raw)==self.meta[key]['packet_sha'],'incorrect program')
                mid=self.mutate(raw,1 if key in dest else -1)
            else:
                payload=self.supply if self.mode=='float' else {k:unpack(self.supply[k],self.scale) for k in dest}
                mid=now()
                self.on=joined(payload,dest)
            self.active=dest
            updated=now()
            shas=self.audit(dest if self.mode=='merged' else '')
            end=now()
            return dict(sha=shas,pre_ns=mid-start,write_ns=updated-mid,audit_ns=end-updated,
                        switch_ns=end-start,charged_ns=(end if self.mode=='merged' else updated)-start)

    def read(self,x,s):
        start=now()
        q=self.q[s]
        scale=self.scale[s]
        y=t.empty((len(x),H),dtype=t.float32)
        for lo in range(0,H,TILE):
            stop=lo+TILE
            self.scratch.copy_(q[lo:stop])
            self.scratch.mul_(scale[lo:stop])
            t.mm(x,self.scratch.T,out=y[:,lo:stop])
        self.scratch.zero_()
        end=now()
        if self.on:
            a,b=self.on[s]
            y.addmm_(x@a.T,b.T)
        extra=now()-end
        self.account.append((s,end-start,extra))
        return y

    def margin(self,paths):
        with self.lock:
            self.account=[]
            begin=now()
            y=paths.margins(self.m,[])
            finish=now()
            need([s for s,*_ in self.account]==[17,17,17,23] and y.shape==(1,) and t.isfinite(y).all(),'call')
            return dict(margin=float(y[0]),projection=self.account,call_ns=finish-begin)
