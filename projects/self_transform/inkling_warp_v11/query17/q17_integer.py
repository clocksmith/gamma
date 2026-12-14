"""Q801 has different field dimensions from I801. Neither layout is interchangeable."""
from hashlib import sha256
import threading
import torch as t
from precision import quantize, Q16
from lattice import need,sha,view,byte_axis,nearest,IntegerRank,HEADER
from batches import SITES
from q17_graph import SLOT,DIMS,QUERY_FLOAT,QUERY_HALF,QUERY_CODES

INITIAL=(QUERY_CODES,Q16[1])
DOMAIN=b'Q801 L17 queries L23 outputs with fixed Q16 L17 output\0'+b''.join(map(bytes.fromhex,(*INITIAL,Q16[0])))
HEADER_BYTES=HEADER.pack(b'Q801',1,22,*SITES,3072,2304,0,4,0,43040)

def encode(params,scales):
    body=[HEADER_BYTES]
    for s in SITES:
        a,b=params[s]
        h,w=DIMS[s]
        need(a.shape==(4,w) and b.shape==(h,4) and scales[s].shape==(h,1),'geometry')
        need(t.isfinite(scales[s]).all() and scales[s].min()>0,'invalid row scales')
        u,su=byte_axis(b.detach().double()/scales[s],0)
        v,sv=byte_axis(a.detach().double(),1)
        mul=nearest(su*sv*(1<<22))
        need(t.isfinite(mul).all() and mul.max()<=2147483647,'multiplier')
        body.extend(bytes(view(x)) for x in (mul.int(),u,v))
    payload=b''.join(body)
    return payload+sha256(DOMAIN+payload).digest()

def decode(data):
    need(type(data) is bytes and len(data)==43104 and data[:32]==HEADER_BYTES,'packet')
    need(data[-32:]==sha256(DOMAIN+data[:-32]).digest(),'integrity')
    z=bytearray(data[32:-32])
    out={}
    for i,s in enumerate(SITES):
        offset=i*21520
        h,w=DIMS[s]
        c=t.frombuffer(z,dtype=t.int32,count=4,offset=offset)
        u=t.frombuffer(z,dtype=t.int8,count=h*4,offset=offset+16).view(h,4)
        v=t.frombuffer(z,dtype=t.int8,count=w*4,offset=offset+16+h*4).view(4,w)
        need((c>=0).all() and min(u.min(),v.min())>=-127,'factor range')
        out[s]=IntegerRank(u,v,c)
    return out

def deploy(m,output):
    """Release the unquantized query and replace both aliases with the current view."""
    key=SLOT[17]
    full='model.layers.17.'+key
    w=m.layers[17][key]
    need(output.m is m and not output.active and output.roots()==Q16,'starting state')
    need(m.d[full] is w and sha(w)==QUERY_FLOAT and sha(w.half())==QUERY_HALF,'wrong query')
    q,s=quantize(w.half().float())
    need(sha(q,s)==QUERY_CODES,'query precision')
    m.d[full]=m.layers[17][key]=q.float()*s
    state=Pair(m,{17:q,23:output.q[23]},{17:s,23:output.scale[23]})
    need(state.snapshot()[0]==INITIAL,'bad base')
    return state

class Pair:
    """Sole writer, inference serialized by the caller. Preflight both matrices."""
    def __init__(self,m,q,scale):
        self.m=m
        self.q=q
        self.scale=scale
        self.guard=threading.Lock()
        self.active=None

    def snapshot(self):
        digests=[]
        views=[]
        for s in SITES:
            w=self.m.layers[s][SLOT[s]]
            need(w is self.m.d[f'model.layers.{s}.'+SLOT[s]],'alias')
            for sl in t.split(t.arange(len(w)),64):
                a,b=int(sl[0]),int(sl[-1])+1
                need(t.equal(w[a:b],self.q[s][a:b]*self.scale[s][a:b]),'stale view')
            digests.append(sha(self.q[s],self.scale[s]))
            views.append(sha(w))
        return tuple(digests),tuple(views)

    @t.no_grad()
    def change(self,data,inverse=False):
        with self.guard:
            fields=decode(data)
            key=sha(data)
            need(self.active==(key if inverse else None),'installation mismatch')
            before=[]
            for write in (False,True):
                for s in SITES:
                    rows=self.q[s]
                    changed=0
                    maxabs=0
                    for lo in range(0,len(rows),64):
                        hi=lo+64
                        y=rows[lo:hi]
                        delta=fields[s].section(lo,hi)
                        z=y.int()-delta if inverse else y.int()+delta
                        if not write:
                            if z.min() < -32768 or z.max()>32767:raise OverflowError('outside lattice')
                            changed+=int(delta.count_nonzero())
                            maxabs=max(maxabs,int(z.abs().max()))
                        else:
                            y.copy_(z)
                            self.m.layers[s][SLOT[s]][lo:hi].copy_(y.float()*self.scale[s][lo:hi])
                    if not write:before.append(dict(changed=changed,peak=maxabs))
            self.active=None if inverse else key
            return before
