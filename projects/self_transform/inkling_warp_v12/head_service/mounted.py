"""Head-comparison route. Use the original product and writer binaries unchanged."""
import torch
import read_sites as rs
from shared import writer,native,library,need,dot,convert
from product import SITES
from packets import decode_small
from time import perf_counter_ns as tick

ROUNDS=('M I L F','I F M L','F L I M','L M F I')
ORDERS=tuple(s.split() for s in ROUNDS+ROUNDS[::-1])
MODES={'M':2,'I':1}


class MatchedOwner(writer.Owner):
    """Retain the writer's unmodified stamps. Add the missing hash work inside each M call."""
    def __init__(self,*args):
        self.frames=[]
        super().__init__(*args)

    def account(self,kind,stamp):
        need(len(stamp)==32,'scale or indexed digest')
        if self.mode==MODES['I']:
            # state_stamp (native) or Owner.aux (Python) just hashed both of these.
            sizes=(self.offset.nbytes,self.side.nbytes)
            result=stamp
        else:
            # No saved source or dummy index. Hash existing live slices, then three digests.
            raw=memoryview(self.w).cast('B')
            off=raw[:868]
            values=raw[868:131396]
            sizes=(off.nbytes,values.nbytes)
            result=writer.digest(stamp+writer.digest(off)+writer.digest(values))
        need(sizes==(868,130528) and self.e.nbytes==6912,'matched hash input')
        self.frames.append([kind,*sizes,3*len(stamp),result.hex()])

    def aux(self):
        stamp=super().aux()
        self.account('owner',stamp)
        return stamp

    def move(self,dest):
        seal=super().move(dest)
        self.account('native',seal[96:])
        return seal


class Hybrid(rs.Projection):
    def __init__(self,model,w,reference):
        super().__init__(model,w)
        self.reader=library()
        self.api=native()
        self.targets=convert(reference)
        self.claim=None
        self.hybrid=False

    @property
    def active(self):
        return self.hybrid or super().active

    def prepare(self,tag,raw):
        need(tag in ('M','I','F','L') and not self.busy and not self.active and self.claim is None and
             not self.trace and self.words.ctypes.data==self.address,'prepare')
        self.name=tag
        if tag in MODES:
            self.claim=MatchedOwner(self.api,self.words,MODES[tag],self.targets)
            self.claim.check()
            need(len(self.claim.frames)==2,'registration stamps')
        else:
            self.claim=decode_small(raw)

    def step(self,dest):
        need(not self.active and not self.busy and self.claim is not None and self.name in MODES and
             self.claim.w is self.words and self.address==self.words.ctypes.data,'switch')
        t0=tick()
        origin=self.claim.pos
        begin=len(self.claim.frames)
        seal=self.claim.move(dest)
        frames=len(self.claim.frames)-begin
        need(frames==1+int(origin==writer.RAW),'move stamps')
        return dict(source=origin,target=dest,ns=tick()-t0,digest=seal.hex(),frames=frames)

    def select(self):
        need(self.claim is not None and not self.active and not self.busy,'select')
        if self.name in MODES:
            need(self.claim.pos==1 and self.claim.mode==MODES[self.name],'active A')
            self.activate()
            self.hybrid=True
        else:
            self.activate(False,[self.claim],self.name=='L')
        need(self.active,'active reader')

    def stop(self):
        need(self.active and not self.busy,'release')
        self.activate()
        self.hybrid=False
        need(not self.active and not self.factors,'no overlay')

    def release(self):
        need(not self.active and not self.trace and not self.busy and self.claim is not None,'live')
        if self.name in MODES:
            need(self.claim.pos==writer.RAW,'BF16')
            self.claim.check()
            rec=self.claim.bytes()
            need(len(self.claim.frames)==8,'release stamps')
            rec['hash_frames']=self.claim.frames
        else:
            rec=dict(decoded=sum(x.nbytes for pair in self.claim.values() for x in pair))
        self.claim=None
        return rec

    def read(self,x,i,name):
        if name!=rs.bp.O or i not in SITES or not self.hybrid:return super().read(x,i,name)
        need(self.busy and self.name in MODES and self.claim.pos==1 and self.claim.w is self.words and
             not self.half and not self.pairs and not self.overlays and not self.m.active and
             x.device.type=='cpu' and x.dtype==torch.float32 and not x.requires_grad and
             self.address==self.words.ctypes.data,'live projection')
        self.calls.append(i)
        start=rs.now()
        a=x.contiguous()
        self.work=max(self.work,a.nbytes if x.data_ptr()!=a.data_ptr() else 0)
        j=SITES.index(i)
        y=torch.from_numpy(dot(self.reader,self.words[j],self.claim.e[j],self.claim.mode,a.numpy()))
        self.trace.append((i,len(x),rs.now()-start))
        return y


def bind(serve,reference):
    old=serve.read
    need(not old.active and not old.busy and not old.trace and old is serve.rt is serve.m.attention,'mount')
    p=Hybrid(serve.m,old.words,reference)
    serve.rt=serve.read=serve.m.attention=p
    return p
