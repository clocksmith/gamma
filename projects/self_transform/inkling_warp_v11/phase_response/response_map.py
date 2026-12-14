"""PR01, in-place Q16 execution of response-fitted low-rank factors."""
import numpy as np
import hashlib,math,time
import budget_map as bm
from functions import MODES,HEAD,SITES,heads
from fit_budget import Code,table,roster,factors,rotate

SIZE=bm.SIZE
H,W=bm.H,bm.W
TILE=bm.ROWS
check=bm.check
digest=bm.digest

def prefix(site,root,mode,n):
    check(site in SITES and len(bytes.fromhex(root))==32 and mode in MODES and 1<=n<=28,'identity')
    return bm.HEADER.pack(b'PR01',site,MODES.index(mode),n,1,bytes.fromhex(root)[:24])

def bind(header,root):
    check(len(header)<=SIZE-32,'budget')
    header=header.ljust(SIZE-32,b'\x00')
    return header+digest(b'PR01/v1',bytes.fromhex(root),header)

def plain(site,root,mode,c):
    from complex_map import pack_codes
    bits={'byte4':8,'four8':4}[mode]
    n=32//bits
    check(c.u.shape==(H,n) and c.v.shape==(n,W),'fixed code')
    head=prefix(site,root,mode,n)+c.scales.float().numpy().tobytes()
    return bind(head.ljust(224,b'\x00')+pack_codes(c.u,bits)+pack_codes(c.v,bits),root)

def encode(site,root,mode,codes,extra):
    check(mode in HEAD or mode in ('response','geometric'),'map')
    body=prefix(site,root,mode,len(codes))
    ids=b''
    for a,b in codes:
        check(a.bits==b.bits and len(a.value())==H and len(b.value())==W,'factor length')
        check(a.scale>0 and b.scale>0 and a.scale==float(np.float16(a.scale)) and
              b.scale==float(np.float16(b.scale)),'scale')
        body+=bm.TERM.pack(a.desc(),b.desc(),a.scale,b.scale)
        ids+=bm.pack_alphabet(a)+bm.pack_alphabet(b)
    head=body.ljust(200,b'\x00')+(
         bytes(extra.astype('i1')) if mode=='geometric' and extra.shape==(24,) else bytes(24))
    if mode in HEAD:
        check(extra.shape==(len(codes),24) and extra.dtype==np.uint8,'head keys')
        check(len(ids)<=31*672,'rate overrun')
        ids=ids.ljust(31*672,b'\x00')+extra.tobytes()
    elif mode=='response':check(not extra.any(),'unexpected parameters')
    else:check(extra.shape==(24,) and np.isin(extra,bm.ANGLES).all(),'turn')
    return bind(head+ids,root)

def decode(packet,site,root):
    check(type(packet) is bytes and len(packet)==SIZE and bind(packet[:-32],root)==packet,'digest')
    _,j,m,n,_,_=bm.HEADER.unpack_from(packet)
    check(m<len(MODES) and prefix(site,root,MODES[m],n)==packet[:32],'header')
    mode=MODES[m]
    if mode in ('byte4','four8'):
        from complex_map import unpack_codes
        bits=8 if mode=='byte4' else 4
        check(n*bits==32 and not any(packet[32+8*n:224]),'fixed structure')
        scales=np.frombuffer(packet,dtype='<f4',count=2*n,offset=32).reshape(2,n)
        check(np.isfinite(scales).all() and scales.min()>0,'scales')
        start=224+H*4
        a=unpack_codes(bytearray(packet[224:start]),bits,(H,n)).numpy()*scales[0]
        b=unpack_codes(bytearray(packet[start:-32]),bits,(n,W)).numpy()*scales[1,:,None]
        return mode,a,b
    check(not any(packet[32+6*n:200]),'unused descriptors')
    check(mode=='geometric' or not any(packet[200:224]),'unexpected turn')
    angles=np.frombuffer(packet[200:224],dtype='i1')
    check(np.isin(angles,bm.ANGLES).all(),'turn')
    off=224
    limit=224+(31 if mode in HEAD else 32)*672
    code=[]
    for i in range(n):
        u,v,s,t=bm.TERM.unpack_from(packet,32+i*6)
        check(u%8==v%8 and min(s,t)>0 and math.isfinite(s+t),'descriptor')
        pair=[]
        for length,desc,scale in ((H,u,s),(W,v,t)):
            bits,k=desc%8,desc//8
            check(1<=bits<=6 and k in roster('phase',bits),'alphabet')
            d=table(bits,k).shape[1]
            nb=length*bits//8
            check(off+nb<=limit,'rates')
            p=np.frombuffer(packet,dtype='u1',count=nb,offset=off)
            ids=np.unpackbits(p,bitorder='little').reshape(-1,d*bits)@(1<<np.arange(d*bits))
            check(ids.max()<len(table(bits,k)),'word outside dictionary')
            pair.append(Code(bits,k,scale,ids.astype('u1')))
            off+=nb
        code.append(pair)
    check(not any(packet[off:limit]),'unused codes')
    a,b=factors(code)
    if mode in HEAD:
        keys=np.frombuffer(packet,dtype='u1',count=n*24,offset=limit).reshape(n,24)
        check(not any(packet[limit+24*n:-32]),'unused phase bytes')
        for i,(_,part) in enumerate(code):
            b[i]=heads(mode,table(part.bits,part.alphabet)[part.ids],keys[i])*part.scale
    elif mode=='geometric':
        b=rotate(b,-angles)
    check(np.isfinite(b).all(),'nonfinite factor')
    return mode,a,b

def iterate(q,s,a,b,sign,write=False,target=None,obs=None,expected=None):
    h=hashlib.sha256() if expected else None
    worst=0
    count=0
    squared=0.
    # Never allocate a full changed projection or retain an inverse witness.
    totals=np.zeros(len(obs) if obs is not None else 0)
    for j in range(0,H,TILE):
        loc=slice(j,j+TILE)
        z=(a[loc]@b)/s[loc]
        check(np.isfinite(z).all() and np.abs(z).max()<65536,'unrepresentable increment')
        d=bm.nint(z)*sign
        out=bm.safe(q[loc]+d)
        if target is not None:
            diff=d*s[loc]-target[loc]
            squared+=float(np.square(diff).sum())
            for k,batch in enumerate(obs):
                residual=diff@batch.T
                totals[k]+=np.square(residual).sum()
            count+=int(np.count_nonzero(d))
            worst=max(worst,int(np.abs(out).max()))
        if h:h.update(out.astype(np.int16))
        if write:q[loc]=out
    if h:
        h.update(s)
        check(h.hexdigest()==expected,"inverse preflight failed")
    return dict(changed=count,peak=worst,sse=squared,errors=totals.tolist())

def transition(packet,site,root,q,s,from_sha,sign,target=None,obs=None):
    start=time.perf_counter()
    check(q.dtype==np.int16 and q.shape==(H,W) and q.flags.c_contiguous and q.flags.writeable,'matrix')
    check(s.dtype==np.float32 and s.shape==(H,1) and s.flags.c_contiguous and np.isfinite(s).all()
          and s.min()>0 and not np.shares_memory(q,s),'scale')
    check(sign in (-1,1) and (sign<0 or root==from_sha) and digest(q,s).hex()==from_sha,'initial state')
    mode,a,b=decode(packet,site,root)
    decoded=time.perf_counter()
    iterate(q,s,a,b,sign,expected=root if sign<0 else None)
    ready=time.perf_counter()
    metrics=iterate(q,s,a,b,sign,True,target,obs)
    written=time.perf_counter()
    after=digest(q,s).hex()
    check(sign>0 or after==root,'inverse failed')
    end=time.perf_counter()
    return dict(mode=mode,sha=after,decode_s=decoded-start,preflight_s=ready-decoded,
                commit_measure_s=written-ready,check_s=end-written,total_s=end-start,
                expanded=a.nbytes+b.nbytes,**metrics)

def execute(packet,site,root,q,s,target,obs):
    f=transition(packet,site,root,q,s,root,1,target,obs)
    inv=transition(packet,site,root,q,s,f['sha'],-1)
    return dict(packet_sha=digest(packet).hex(),packet_bytes=len(packet),apply=f,undo=inv)
