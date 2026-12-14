"""BC01, executable on the signed row lattice using a bounded workspace."""
import hashlib,math,struct,time
from pathlib import Path
import numpy as np
from fit_budget import Code,MAXR,CAP,ANGLES,rotate,factors,table
from books import roster

H,W=2304,3072
SIZE=21760
HEADER=struct.Struct('<4sBBBB24s')
TERM=struct.Struct('<BBee')
ROWS=64
RAW=(4,8)
def check(ok,what):
    if not ok:raise ValueError(what)

def digest(*items):
    d=hashlib.sha256()
    for x in items:d.update(x)
    return d.digest()

def alphabet_bytes(method):
    return b''.join(table(b,k).tobytes() for b in range(1,7) for k in roster(method,b))

def header(site,root,mode,n):
    check(site in (11,17,23) and 1<=n<=28 and mode in (0,1,4,8),'invalid site/count')
    check(len(bytes.fromhex(root))==32,'root')
    return HEADER.pack(b'BC01',site,mode,n,1,bytes.fromhex(root)[:24])

def seal(body,root):
    check(len(body)<=SIZE-32,'packet over budget')
    body=body.ljust(SIZE-32,b'\x00')
    # Full starting digest enters this integrity check. These digests are not authentication.
    return body+digest(b'BC01/v1',bytes.fromhex(root),body)

def pack_alphabet(v):
    tab=table(v.bits,v.alphabet)
    n=v.bits*tab.shape[1]
    check(1<=n<=8 and v.ids.ndim==1 and np.issubdtype(v.ids.dtype,np.unsignedinteger)
          and v.ids.max()<len(tab),'coefficient')
    return np.packbits((v.ids[:,None]>>np.arange(n))&1,bitorder='little').tobytes()

def encode(site,root,codes,angles,live=False):
    angles=np.asarray(angles)
    check(angles.shape==(24,) and np.isin(angles,ANGLES).all(),'angle')
    body=header(site,root,int(live),len(codes))
    payload=b''
    for u,v in codes:
        check(u.bits==v.bits and u.value().shape==(H,) and v.value().shape==(W,),'factor shape')
        check(u.scale>0 and v.scale>0 and math.isfinite(u.scale+v.scale) and
              u.scale==float(np.float16(u.scale)) and v.scale==float(np.float16(v.scale)),'binary16 scales')
        body+=TERM.pack(u.desc(),v.desc(),u.scale,v.scale)
        payload+=pack_alphabet(u)+pack_alphabet(v)
    body=body.ljust(200,b'\x00')+angles.astype('i1').tobytes()+payload
    return seal(body,root)

def fixed(site,root,c,bits):
    # Same coefficients and ordering as the earlier CX01 fixed-width reference.
    from complex_map import pack_codes
    r=32//bits
    check(bits in RAW and tuple(c.u.shape)==(H,r) and tuple(c.v.shape)==(r,W),'fixed shape')
    body=header(site,root,bits,r)+c.scales.float().numpy().tobytes()
    return seal(body.ljust(224,b'\x00')+pack_codes(c.u,bits)+pack_codes(c.v,bits),root)

def decode(packet,site,root):
    check(type(packet) is bytes and len(packet)==SIZE,'size')
    check(seal(packet[:-32],root)==packet,'packet checksum')
    magic,j,mode,n,version,bind=HEADER.unpack_from(packet)
    check(packet[:32]==header(site,root,mode,n),'header')
    if mode in RAW:
        from complex_map import unpack_codes
        check(n*mode==32 and not any(packet[32+8*n:224]),'fixed descriptor')
        scales=np.frombuffer(packet,dtype='<f4',count=2*n,offset=32).reshape(2,n)
        check(np.isfinite(scales).all() and scales.min()>0,'fixed scales')
        start=224+H*4
        a=unpack_codes(bytearray(packet[224:start]),mode,(H,n)).numpy()*scales[0]
        b=unpack_codes(bytearray(packet[start:-32]),mode,(n,W)).numpy()*scales[1,:,None]
        return a,b,np.zeros(24,dtype='i1'),False
    check(not any(packet[32+6*n:200]),'padding')
    angles=np.frombuffer(packet[200:224],dtype='i1')
    check(np.isin(angles,ANGLES).all(),'angle')
    offset=224
    codes=[]
    for i in range(n):
        a,b,x,y=TERM.unpack_from(packet,32+6*i)
        check(min(x,y)>0 and math.isfinite(x+y) and a%8==b%8,'descriptor')
        pair=[]
        for m,desc,scale in ((H,a,x),(W,b,y)):
            bits,k=desc%8,desc//8
            check(1<=bits<=6 and k in roster('phase',bits),'decoder index')
            tab=table(bits,k)
            count=bits*m//8
            length=bits*tab.shape[1]
            check(offset+count<=SIZE-32,'excess coefficients')
            raw=np.frombuffer(packet,dtype='u1',count=count,offset=offset)
            ids=(np.unpackbits(raw,bitorder='little').reshape(-1,length)@np.left_shift(1,np.arange(length)))
            check(ids.max()<len(tab),'unassigned word')
            pair.append(Code(bits,k,scale,ids.astype('u1')))
            offset+=count
        codes.append(pair)
    check(not any(packet[offset:-32]),'payload padding')
    a,b=factors(codes)
    return a,b,angles,bool(mode)

def safe(x):
    check(np.min(x)>=-32768 and np.max(x)<=32767,'intermediate overflow')
    return x

def nint(x):
    return np.copysign(np.floor(abs(x)+.5),x).astype(np.int32)

def div(n,d):
    return np.sign(n)*((abs(n)+d//2)//d)

def step(words,field,scale,angle,live,direction):
    # The numerator fits in i32 even for 128 * 12 * -32768.
    q=words.astype(np.int32)
    delta=field/scale
    check(np.isfinite(delta).all() and np.abs(delta).max()<65536,'unrepresentable displacement')
    inc=nint(delta)*direction
    if not live:
        return safe(q+inc)
    a=np.repeat(angle.astype(np.int32),64)
    d=4096+a*a
    x,y=q[:,0::2],q[:,1::2]
    x=safe(x-div(a*y,64))
    y=safe(y+div(128*a*x,d))
    x=safe(x-div(a*y,64))
    x=safe(x+inc[:,::2])
    y=safe(y+inc[:,1::2])
    x=safe(x+div(a*y,64))
    y=safe(y-div(128*a*x,d))
    x=safe(x+div(a*y,64))
    q[:,::2],q[:,1::2]=x,y
    return q

def walk(q,s,a,b,angles,live,direction,write=False,target=None):
    ss=moved=0.
    changed=peak=0
    for pos in range(0,H,ROWS):
        sl=slice(pos,pos+ROWS)
        field=a[sl]@b
        out=step(q[sl],field,s[sl],angles,live,direction)
        if target is not None:
            delta=(out-q[sl])*s[sl]
            ss+=np.square(delta-target[sl]).sum()
            moved+=np.square(delta).sum()
            changed+=int(np.count_nonzero(delta))
            peak=max(peak,int(np.abs(out).max()))
        if write:q[sl]=out
    return dict(sse=float(ss),moved_ss=float(moved),changed=changed,peak=peak)

def transition(q,s,site,root,prior,packet,direction,target=None):
    start=time.perf_counter()
    check(direction in (-1,1) and (direction==-1 or prior==root),'direction')
    check(q.flags.c_contiguous and q.flags.writeable and s.flags.c_contiguous and q.dtype==np.int16
          and s.dtype==np.float32 and q.shape==(H,W) and s.shape==(H,1) and
          not np.shares_memory(q,s) and np.isfinite(s).all() and s.min()>0,'grid')
    check(digest(q,s).hex()==prior,'state')
    a,b,angles,live=decode(packet,site,root)
    if not live and angles.any():
        b=rotate(b,-angles)
    mark=time.perf_counter()
    walk(q,s,a,b,angles,live,direction)
    mid=time.perf_counter()
    metrics=walk(q,s,a,b,angles,live,direction,True,target)
    stop=time.perf_counter()
    after=digest(q,s).hex()
    check(direction>0 or after==root,'inverse')
    end=time.perf_counter()
    return dict(**metrics,sha=after,read_s=mark-start,preflight_s=mid-mark,write_and_measure_s=stop-mid,
                check_s=end-stop,total_s=end-start,expanded_bytes=a.nbytes+b.nbytes)

def pair(q,s,site,root,packet,target,ss):
    fwd=transition(q,s,site,root,root,packet,1,target)
    inv=transition(q,s,site,root,fwd['sha'],packet,-1)
    return dict(packet_sha=digest(packet).hex(),packet_bytes=len(packet),apply=fwd,undo=inv,
                relative=math.sqrt(fwd['sse']/ss))
