"""Only immutable programs, their common directory, and digests survive a move."""
import os,ctypes as c,threading
from functools import lru_cache
import group_ops as g
import program12 as lib
import merge12 as inc
from site_runtime import Sites
from program12 import require

@lru_cache(maxsize=1)
def api():
    f=c.CDLL(os.environ['DIRECT'])
    P,I,C=c.c_void_p,c.c_int,c.POINTER(lib._Op)
    f.register_bands.argtypes=(P,I,C,P,P)
    f.apply_bands.argtypes=(P,I,C,P,I,P,I,I,I,P)
    f.apply_q.argtypes=(P,I,I,P,P,I,I,P)
    f.scalar_direct.argtypes=(c.c_uint32,I,P)
    return f


class Bank:
    spans=Sites.spans

    def __init__(self,matrices,packets):
        require(tuple(sorted(matrices))==g.SITES,'sites')
        require(type(packets)==tuple and len(packets) in (1,3) and
                all(type(p)==bytes for p in packets) and len(set(packets))==len(packets),'menu')
        self.data={k:matrices[k] for k in g.SITES}
        self.owner=self.spans()
        self.lock=threading.Lock()
        self.root=self.live=g.anchors(self.data)
        self.order=''
        self.packets=packets
        self.good=True
        self.q=len(packets)==1
        book,mem=self.expand()
        counts={}
        labels=b''
        if not self.q:
            for k,w in self.data.items():
                label=(c.c_uint8*24)()
                stats=(c.c_int64*5)()
                status=api().register_bands(w.ctypes.data,len(w),book[k].operations,label,stats)
                require(status==0 and sum(stats[2:])==96,'registration failed')
                counts[str(k)]=list(stats)
                labels+=bytes(label)
        self.labels=labels
        self.fingerprint=self.identity()
        require(self.live==g.anchors(self.data),'registration wrote weights')
        self.report=dict(bytes=len(labels),packed=labels.hex(),counts=counts,expansion=mem,
                         program_bytes=sum(map(len,self.packets)),binding=self.fingerprint.hex())

    def identity(self):
        require(type(self.labels)==bytes and type(self.packets)==tuple and
                all(type(p)==bytes for p in self.packets),'immutable menu')
        return g.sha(b'Directory 1\0'+bytes([int(self.q)])+bytes.fromhex(self.root)+
                     b''.join(map(g.sha,self.packets))+self.labels)

    def expand(self):
        if self.q:
            require(self.packets[0].startswith(inc.Q_MAGIC),'only standalone Q')
            paired,rows=inc.decode(self.packets[0])
            require(not paired,'paired low-rank')
            return rows,sum(x.nbytes+y.nbytes for x,y in rows.values())
        sites=zip(*(g.decode(p) for p in self.packets))
        book={k:lib.Program([(q,1) for q in arr]) for k,arr in zip(g.SITES,sites,strict=True)}
        return book,sum(v.nbytes for v in book.values())

    def move(self,name):
        with self.lock:
            require(self.good and self.fingerprint==self.identity() and self.owner==self.spans() and
                    self.live==g.anchors(self.data),'owner changed')
            require(type(name)==str and self.order!=name and (
                (self.q and name in ('','Q')) or
                (not self.q and len(set(name))==len(name) and set(name)<=set('ABC'))),'invalid command')
            before=self.order
            i=0
            while i<min(len(before),len(name)) and before[i]==name[i]:i+=1
            steps=([1 if name else -1] if self.q else
                   [64-ord(x) for x in before[i:][::-1]]+[ord(x)-64 for x in name[i:]])
            command=(c.c_int*len(steps))(*steps)
            book,mem=self.expand()
            def call(write):
                out={}
                for j,(k,x) in enumerate(self.data.items()):
                    stat=(c.c_int64*3)()
                    if self.q:
                        rows,inc16=book[k]
                        flag=api().apply_q(x.ctypes.data,len(x),len(inc16),rows.ctypes.data,inc16.ctypes.data,
                                            steps[0],write,stat)
                    else:
                        label=(c.c_uint8*24).from_buffer_copy(self.labels,j*24)
                        flag=api().apply_bands(x.ctypes.data,len(x),book[k].operations,label,len(steps),command,
                                               not before,not name,write,stat)
                    require(flag==0,'command ABI')
                    out[str(k)]=list(stat)
                return out
            first=call(0)
            if any(a[0] for a in first.values()):raise OverflowError(first)
            self.good=False
            require(first==call(1),'commit disagreement')
            self.live=g.anchors(self.data)
            require(name or self.live==self.root,'wrong root')
            self.order=name
            self.good=True
            return dict(name=name,ops=steps,sha=self.live,checks=first,
                        expanded=mem+c.sizeof(command)+(0 if self.q else 24))
