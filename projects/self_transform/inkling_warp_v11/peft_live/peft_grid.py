"""One resident row lattice. All migrations preflight every tile before the first write."""
import hashlib, struct, sys, time, weakref
import torch as t
from public_data import require,digest

SIZE=192
SHIFT=22
DOMAIN=b'Inkling attention PEFT import v1\x00'
# Global header and one projection header followed by its multipliers, B and A.
GLOBAL=struct.Struct('<4sHH32s')
SITE=struct.Struct('<HHHHH')

def bytes_of(x):
    require(x.device.type=='cpu' and x.is_contiguous() and sys.byteorder=='little','CPU tensor layout')
    return memoryview(x.numpy()).cast('B')

def rounded(z):
    return z.sign()*(z.abs()+0.5).floor()

def code_component(x,dim):
    s=x.abs().amax(dim=dim,keepdim=True)/127
    q=rounded(x/t.where(s==0,1.,s))
    require(bool((q.abs()<=127).all()),'component range')
    return q.to(t.int8),s.reshape(-1)

def encode(pairs,gain,scales,root):
    pieces=[GLOBAL.pack(b'PA81',SHIFT,len(pairs),bytes.fromhex(root))]
    for (i,k),(a,b) in sorted(pairs.items()):
        v,sa=code_component(a.double(),1)
        u,sb=code_component(b.double()*gain/scales[i,k].double(),0)
        mult=rounded(sa*sb*2**SHIFT)
        require(bool(((mult>=0)&(mult<2**31)).all()),'fixed coefficient overflow')
        tag=k.encode('ascii')
        pieces.extend([SITE.pack(i,len(tag),a.shape[1],b.shape[0],len(a)),tag,
                       bytes_of(mult.int()),bytes_of(u),bytes_of(v)])
    content=b''.join(pieces)
    return content+hashlib.sha256(DOMAIN+content).digest()

def decode(packet,shapes,rank,root):
    require(type(packet) is bytes and packet[-32:]==hashlib.sha256(DOMAIN+packet[:-32]).digest(),'packet integrity')
    require(GLOBAL.unpack_from(packet)==(b'PA81',SHIFT,len(shapes),bytes.fromhex(root)), 'packet base or count')
    data=memoryview(bytearray(packet[:-32]))
    ptr=GLOBAL.size
    out={}
    for key,(height,width) in sorted(shapes.items()):
        i,n,w,h,r=SITE.unpack_from(data,ptr)
        ptr+=SITE.size
        require((i,bytes(data[ptr:ptr+n]).decode('ascii'))==key and (h,w,r)==(height,width,rank),'site roster')
        ptr+=n
        mul=t.frombuffer(data[ptr:ptr+r*4],dtype=t.int32)
        ptr+=r*4
        u=t.frombuffer(data[ptr:ptr+h*r],dtype=t.int8).view(h,r)
        ptr+=h*r
        v=t.frombuffer(data[ptr:ptr+w*r],dtype=t.int8).view(r,w)
        ptr+=w*r
        require(mul.min().item()>=0 and min(u.min().item(),v.min().item())>=-127,'factor range')
        # Each product and every possible partial sum is exact in IEEE binary64.
        require(int(mul.long().sum())*127**2<2**53,'unsafe integer accumulation')
        out[key]=(u,v,mul)
    require(ptr==len(data),'packet length')
    return out

def floating(coded,scales):
    return {k:(v.float(),(u.double()*mul.double()*scales[k].double()*2.**-SHIFT).float())
            for k,(u,v,mul) in coded.items()}

def tile_float(ab,gain,sl):
    a,b=ab
    return (b[sl].double()@a.double())*gain

def tile_int(coded,sl):
    u,v,mul=coded
    x=((u[sl].double()*mul.double())@v.double()).long()
    return x.sign()*((x.abs()+(1<<(SHIFT-1)))>>SHIFT)

def rounded_field(key,sl,values,gain,scale):
    if gain is None:
        return tile_int(values[key],sl)
    return rounded(tile_float(values[key],gain,sl)/scale[sl].double()).long()

def parts(h):
    for start in range(0,h,SIZE):
        yield slice(start,min(start+SIZE,h))

def distances(pairs,gain,coded,scales):
    records=[]
    for k,(a,b) in pairs.items():
        site=dict(layer=k[0],name=k[1],weight_count=b.size(0)*a.size(1),published_ss=0.,
                  direct_sse=0.,compact_sse=0.,compressed_sse=0.,nz_direct=0,nz_compact=0)
        u,v,mul=coded[k]
        site['zero_components']=int((mul==0).sum())
        for sl in parts(b.size(0)):
            ref=tile_float((a,b),gain,sl)
            unit=scales[k][sl].double()
            one=rounded(ref/unit)
            two=tile_int(coded[k],sl)
            before=(u[sl].double()*mul.double()@v.double())*2.**-SHIFT
            site['published_ss']+=float(ref.square().sum())
            site['direct_sse']+=float((ref-one*unit).square().sum())
            site['compact_sse']+=float((ref-two*unit).square().sum())
            site['compressed_sse']+=float((ref-before*unit).square().sum())
            site['nz_direct']+=int(one.count_nonzero())
            site['nz_compact']+=int(two.count_nonzero())
        records.append(site)
    return records

class Lattice:
    def __init__(self,m,shapes):
        self.m=m
        self.q={}
        self.scale={}
        self.ledger={}
        self.installed=None
        for key,(h,w) in sorted(shapes.items()):
            i,name=key
            label=f'model.layers.{i}.'+name
            x=m.layers[i][name]
            require(x is m.d[label] and x.dtype==t.float32 and x.shape==(h,w),'wrong source')
            old=weakref.ref(x)
            s=x.abs().amax(1,keepdim=True)
            require(bool(t.isfinite(s).all()),'nonfinite projection')
            s=t.where(s==0,1.,s)/16384.
            q=(x/s+0.5).floor().short()
            require(int(q.abs().max())<=16384,'invalid initial code')
            self.ledger[label]={'shape':[h,w],'scale_sha':digest(bytes_of(s)),'code_sha':digest(bytes_of(q))}
            self.q[key]=m.d[label]=m.layers[i][name]=q
            self.scale[key]=s
            del x
            require(old() is None,'original projection retained')
        self.initial,self.initial_hash_s=self.snapshot()

    def snapshot(self):
        start=time.perf_counter()
        sites={}
        agg=hashlib.sha256(DOMAIN)
        for k,q in self.q.items():
            i,name=k
            label=f'model.layers.{i}.'+name
            require(self.m.d[label] is self.m.layers[i][name] is q, 'authoritative alias')
            code_sha=digest(bytes_of(q))
            scale_sha=digest(bytes_of(self.scale[k]))
            require(scale_sha==self.ledger[label]['scale_sha'],'changed row scale')
            sites[label]=code_sha
            agg.update(label.encode('ascii')+b'\x00'+bytes.fromhex(code_sha+scale_sha))
        return {'root':agg.hexdigest(),'codes':sites},time.perf_counter()-start

    def move(self,values,gain,sign,identity):
        require(sign in (-1,1) and self.installed==(identity if sign<0 else None),'unmatched transaction')
        require(set(values)<=set(self.q) and values,'invalid selection')
        over=0
        peak=0
        started=time.perf_counter()
        # One thread of control, no optimizer, RNG or inference between the two passes.
        for k in values:
            q=self.q[k]
            for sl in parts(q.size(0)):
                d=rounded_field(k,sl,values,gain,self.scale[k])
                dest=q[sl].long()+sign*d
                peak=max(peak,int(dest.abs().max()))
                over+=int(((dest>32767)|(dest< -32768)).count_nonzero())
                del dest,d
        ready=time.perf_counter()
        if not over:
            for k in values:
                q=self.q[k]
                for sl in parts(q.size(0)):
                    d=rounded_field(k,sl,values,gain,self.scale[k])
                    q[sl].copy_(q[sl].long()+sign*d)
                    del d
            self.installed=identity if sign>0 else None
        done=time.perf_counter()
        state,check_s=self.snapshot()
        require(over==0 or sign==1,'unexpected inverse overflow')
        if over or sign<0:
            require(state==self.initial,'rollback mismatch')
        else:
            for k in self.q.keys()-values.keys():
                i,name=k
                label=f'model.layers.{i}.'+name
                require(state['codes'][label]==self.initial['codes'][label],'unselected projection changed')
        return dict(state=state,overflows=over,abs_peak=peak,preflight_s=ready-started,commit_s=done-ready,check_s=check_s)
