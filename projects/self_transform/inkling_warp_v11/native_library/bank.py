"""Exactly three fixed numerical adapters, recovered in publication component order."""
import gc,struct,lzma,zlib,time
from pathlib import Path
import numpy as np
import coords as co
from axes import require
import project

INDEX=(1,2,6)
KEYS=list(project.keys())
COUNT=6881280+26738688+34996224
UID=b'TRF3'
HDR=struct.Struct('<4sBBII32s')
RAW=(6881280,26738688,34996224)
assert len(KEYS)==120
NAMES=['raw','DEFLATE','DEFLATE_planes','XZ','XZ_planes']

def specifications():
    from public_data import roster,sites
    rows=roster(Path('../peft_check'))
    return [sites(rows[i-1][1]) for i in INDEX]

def planes(raw,b):
    return np.frombuffer(raw,'u1').reshape(-1,b).T.copy().tobytes()

def compress(raw,b):
    transposed=planes(raw,b)
    def work(i):
        if not i:return raw
        d=raw if i%2 else transposed
        if i<3:return zlib.compress(d,9)
        return lzma.compress(d,preset=3)
    best=None
    stats=[]
    for i,k in enumerate(NAMES):
        t=time.perf_counter()
        blob=work(i)
        stats.append(dict(name=k,seconds=time.perf_counter()-t,size=len(blob)))
        if best is None or len(blob)<len(best[1]):best=i,blob
    return *best,stats

def expand(blob,i,length,width):
    if not i:out=blob
    elif i<=2:
        dec=zlib.decompressobj()
        out=dec.decompress(blob,length+1)
        require(dec.eof and not dec.unused_data and not dec.unconsumed_tail,'deflate bounds')
    else:
        dec=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=128*1024**2)
        out=dec.decompress(blob,max_length=length+1)
        require(dec.eof and not dec.unused_data,'xz bounds')
    require(length==len(out),'component bytes')
    if i in (2,4):
        return np.frombuffer(out,'u1').reshape(width,-1).T.copy().tobytes()
    return out

def pack_releases():
    import torch
    from public_data import roster,read_public
    records=roster(Path('../peft_check'))
    specs=specifications()
    catalog={project.label(k):dict(dtype='BF16',shape=list(s)) for k,s in specs[-1].items()}
    require(list(specs[-1])==KEYS,'all affected slots')
    envelope=bytearray()
    summary=[]
    for pos,idx in enumerate(INDEX):
        pin,v=records[idx-1]
        width=2 if pos==2 else 4
        require(v['rank']==(32 if pos==2 else 16) and v['alpha']==32 and
           v['dtype']==(['BF16'] if pos==2 else ['F32']) and v['payload_bytes']==RAW[pos],'fixed rank')
        start=time.perf_counter()
        arrays,proof=read_public(pin,v,catalog)
        received=time.perf_counter()-start
        payload=bytearray()
        for key in specs[pos]:
            for x in arrays[key]:
                vals=x.contiguous().numpy().view('<u4')
                if width==2:
                    require(not np.any(vals&65535),'BF16 tail')
                    vals=(vals>>16).astype('<u2')
                payload.extend(vals.tobytes())
        require(len(payload)==RAW[pos],'payload')
        del arrays
        tag=co.digest(payload)
        t=time.perf_counter()
        method,blob,stats=compress(payload,width)
        require(tag==co.digest(expand(blob,method,len(payload),width)),'lossless')
        envelope.extend(HDR.pack(UID,idx,method,len(payload),len(blob),tag))
        envelope.extend(blob)
        summary.append(dict(index=idx,repo=v['repo'],revision=v['commit'],digest=proof['model']['sha256'],
                     read_s=received,seconds=time.perf_counter()-t,source_bytes=len(payload),code=method,
                     bytes=len(blob),stats=stats,factor_hash=tag.hex(),file_bytes=proof['model']['bytes']))
        print('checked',idx,method,len(payload),len(blob),flush=True)
        del blob,payload
        gc.collect()
    return bytes(envelope),summary

def parse(stream):
    specs=specifications()
    outputs=[]
    position=0
    hashes=[]
    for s,idx in enumerate(INDEX):
        require(position+HDR.size<=len(stream),'short factor frame')
        magic,number,kind,L,count,tag=HDR.unpack_from(stream,position)
        position+=HDR.size
        require(magic==UID and number==idx and 0<=kind<len(NAMES)
           and L==RAW[s] and 0<count<=L and position+count<=len(stream),'unknown numerical descriptor')
        data=expand(stream[position:position+count],kind,L,2 if s==2 else 4)
        position+=count
        require(co.digest(data)==tag,'factor checksum')
        hashes.append(tag.hex())
        full=np.frombuffer(data,dtype='<f4') if s!=2 else (np.frombuffer(data,dtype='<u2').astype('<u4')<<16).view('<f4')
        require(np.isfinite(full).all(),'nonfinite coefficients')
        r=32 if s==2 else 16
        p=0
        local={}
        for key,(h,w) in specs[s].items():
            a=full[p:p+r*w].reshape(r,w)
            p+=r*w
            b=full[p:p+r*h].reshape(h,r)
            p+=r*h
            local[KEYS.index(key)]=(b,a)
        require(p==len(full),'shape mismatch')
        outputs.append(local)
    require(position==len(stream),'trailing data')
    return outputs,hashes

def delta(d,i,sl,w,mask):
    """In publication order. Accumulate products in binary64. No fast math."""
    val=np.zeros((sl.stop-sl.start,w),'<f8')
    for k,group in enumerate(d):
        if mask&(1<<k) and i in group:
            b,a=group[i]
            x=np.zeros_like(val)
            for t in range(len(a)):
                x+=np.multiply(b[sl,t,None],a[t,None,:],dtype='<f8')
            if k<2:x*=2.
            val+=x
    return val
