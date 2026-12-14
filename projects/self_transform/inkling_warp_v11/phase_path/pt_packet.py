"""PT01 packet. Decode all factors afresh from bytes, including on inverse."""
from functools import lru_cache
import math,time
import numpy as np
import fit_budget as ft
import budget_map as bm
from pt_code import MODES,RATES,load_table
from pt_fit import PATH,ContextCode
from path_dp import require

@lru_cache(None)
def old_pin():return bm.digest(bm.alphabet_bytes('phase'))

def header(site,root,mode,n):
    require(site in (11,17,23) and 1<=n<=ft.MAXR and mode in MODES,'site, mode or rank')
    require(len(bytes.fromhex(root))==32,'bad base identity')
    return bm.HEADER.pack(b'PT01',site,MODES.index(mode),n,1,bytes.fromhex(root)[:24])

def seal(payload,root,code):
    require(len(payload)<=bm.SIZE-32,'payload too long')
    payload=payload.ljust(bm.SIZE-32,b'\0')
    return payload+bm.digest(b'PT01/v1',bytes.fromhex(root),old_pin(),bm.digest(code),payload)

def encode(site,root,mode,code,terms,angles):
    data=header(site,root,mode,len(terms))
    require(angles.shape==(24,) and np.isin(angles,ft.ANGLES).all(),'invalid turns')
    pay=[]
    for left,right in terms:
        require(left.bits==right.bits,'mismatched rate')
        data+=bm.TERM.pack(left.desc(),right.desc(),left.scale,right.scale)
        for z,n in ((left,bm.H),(right,bm.W)):
            require(np.isfinite(z.scale) and z.scale>0 and float(np.float16(z.scale))==z.scale
                    and z.value().shape==(n,),'stored scale or dimension')
            if z.alphabet==PATH:
                require(isinstance(z,ContextCode) and z.bits in RATES and z.ids.shape==(n//2,)
                        and int(z.ids.min())>=0 and int(z.ids.max())<4**z.bits,'path code')
                pay.append(np.packbits((z.ids[:,None]>>np.arange(z.bits*2))&1,bitorder='little').tobytes())
            else:pay.append(bm.pack_alphabet(z))
    return seal(data.ljust(200,b'\0')+angles.astype('i1').tobytes()+b''.join(pay),root,code)

def unpack(packet,site,root,mode,code):
    require(type(packet) is bytes and len(packet)==bm.SIZE,'packet size')
    require(seal(packet[:-32],root,code)==packet,'integrity')
    _,_,_,n,_,_=bm.HEADER.unpack_from(packet)
    require(packet[:32]==header(site,root,mode,n),'header')
    require(not any(packet[32+6*n:200]),'bad descriptor padding')
    angles=np.frombuffer(packet,dtype='i1',count=24,offset=200)
    require(np.isin(angles,ft.ANGLES).all(),'bad turn')
    book=load_table(code,mode)
    offset=224
    terms=[]
    for i in range(n):
        left,right,x,y=bm.TERM.unpack_from(packet,32+6*i)
        require(left%8==right%8 and 1<=left%8<=6 and min(x,y)>0 and math.isfinite(x+y),'invalid descriptor')
        pair=[]
        for desc,scale,m in ((left,x,bm.H),(right,y,bm.W)):
            bits,k=desc%8,desc//8
            nbytes=m*bits//8
            require(offset+nbytes<=bm.SIZE-32,'coefficient overflow')
            raw=np.frombuffer(packet,dtype='u1',count=nbytes,offset=offset)
            offset+=nbytes
            if k==PATH:
                require(bits in RATES,'bad path rate')
                stride=2*bits
            else:
                require(k in bm.roster('phase',bits),'unknown alphabet')
                tab=ft.table(bits,k)
                stride=bits*tab.shape[1]
            words=np.unpackbits(raw,bitorder='little').reshape(-1,stride)
            ids=(words@(1<<np.arange(stride))).astype('u1')
            if k==PATH:pair.append(ContextCode(bits,scale,ids,book))
            else:
                require(ids.max()<len(tab),'unused symbol')
                pair.append(ft.Code(bits,k,scale,ids))
        terms.append(tuple(pair))
    require(not any(packet[offset:-32]),'trailing data')
    a,b=ft.factors(terms)
    if angles.any():b=ft.rotate(b,-angles)
    return a,b

def move(q,s,site,root,state,packet,mode,code,direction,measure=None):
    start=time.perf_counter()
    require(direction in (-1,1) and (direction<0 or state==root),'transition')
    require(q.shape==(bm.H,bm.W) and s.shape==(bm.H,1) and q.flags.c_contiguous and q.flags.writeable
            and s.flags.c_contiguous and s.dtype==np.float32 and q.dtype==np.int16
            and not np.shares_memory(q,s) and np.isfinite(s).all() and s.min()>0,'model grid')
    require(bm.digest(q,s).hex()==state,'grid identity')
    a,b=unpack(packet,site,root,mode,code)
    mark=time.perf_counter()
    bm.walk(q,s,a,b,None,False,direction)
    middle=time.perf_counter()
    record=bm.walk(q,s,a,b,None,False,direction,True,measure)
    stop=time.perf_counter()
    key=bm.digest(q,s).hex()
    require(direction>0 or key==root,'inverse mismatch')
    end=time.perf_counter()
    return dict(**record,sha=key,read_s=mark-start,preflight_s=middle-mark,write_and_measure_s=stop-middle,
                check_s=end-stop,total_s=end-start,expanded_bytes=a.nbytes+b.nbytes)

def run(q,s,site,root,mode,code,packet,target,energy):
    f=move(q,s,site,root,root,packet,mode,code,1,target)
    undo=move(q,s,site,root,f['sha'],packet,mode,code,-1)
    repeat=move(q,s,site,root,root,packet,mode,code,1)
    back=move(q,s,site,root,repeat['sha'],packet,mode,code,-1)
    require(f['sha']==repeat['sha'] and undo['sha']==back['sha']==root,'repeat deployment')
    return dict(apply=f,undo=undo,repeat=repeat,back=back,relative=math.sqrt(f['sse']/energy),
                packet_bytes=len(packet),packet_sha=bm.digest(packet).hex())
