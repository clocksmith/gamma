"""Reproduce the three published numerical streams and exact ordered updates."""
import time,json
from pathlib import Path
import numpy as np
import codec as f
import experiment as ex
import bank
from coords import require,lib,P,I,digest
from bank import KEYS
lib.product_tile.argtypes=[I,I,I,P,P,P,I]

def verified(idx):
    return json.loads(Path(f'../factor_entropy/measured/{idx}.json').read_bytes())

def pack_releases():
    summary=[]
    stream=bytearray()
    for s,idx in enumerate(bank.INDEX):
        t=time.perf_counter()
        raw=ex.raw(idx)
        stamp=time.perf_counter()
        ref=verified(idx)
        require(ref['selected']==7 and digest(raw).hex()==ref['input_sha'],'original data')
        record=ref['records']['fields']
        h,g=record['high'];k,j=record['low']
        sizes,width=f.dimensions(idx)
        values=f.split(raw,width)
        high=f.channel(values[0],sizes,h,g)
        low=f.channel(values[1],sizes,k,j) if width==4 else b''
        payload=f.FIELD.pack(h,g,k,j,len(high),len(low))+high+low
        require(len(payload)==record['bytes'] and digest(payload).hex()==record['sha'],'fields')
        pkt=f.frame(idx,7,payload,raw)
        require(len(pkt)==ref['framed'] and digest(pkt).hex()==ref['body_sha'],'canonical packet')
        stream.extend(pkt)
        summary.append(dict(index=idx,bytes=len(pkt),sha=digest(pkt).hex(),factor_hash=ref['input_sha'],
                        read_s=stamp-t,prepare_s=time.perf_counter()-stamp))
        del raw,values,high,low,payload,pkt
        print('recovered public frame',idx,ref['framed'],flush=True)
    require(len(stream)==49893544,'length')
    return bytes(stream),summary

def parse(stream):
    specs=bank.specifications()
    outputs=[];hashes=[]
    position=0
    for s,idx in enumerate(bank.INDEX):
        ref=verified(idx)
        stop=position+ref['framed']
        blob=stream[position:stop]
        require(stop<=len(stream) and digest(blob).hex()==ref['body_sha'],'factor identity')
        data=f.unpack(blob,idx)
        position=stop
        hashes.append(digest(data).hex())
        require(hashes[-1]==ref['input_sha'],'lossless')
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
    val=np.zeros((sl.stop-sl.start,w),'<f8')
    for k,group in enumerate(d):
        if mask&(1<<k) and i in group:
            b,a=group[i]
            tile=b[sl]
            require(a.shape==(len(a),w) and tile.shape==(len(val),len(a)) and
                  all(v.dtype==np.float32 and v.flags.c_contiguous and v.flags.aligned for v in (tile,a)),'factors')
            require(lib.product_tile(len(val),w,len(a),tile.ctypes.data,a.ctypes.data,val.ctypes.data,
                                  2 if k<2 else 1)==0,'ordered product')
    return val
