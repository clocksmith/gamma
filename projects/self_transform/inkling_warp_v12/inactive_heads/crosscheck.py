"""Check direct products against FP64. The oracle only materializes 32 rows at a time."""
from pathlib import Path
import hashlib,json,sys,platform
import numpy as np
from shared import native,library,fixtures,need,original,convert,pack_metadata,writer,boundaries,dot,MIX,digest

SIZES=(1,8,32,128)


def tile(words,e,mode):
    # Decode the three-head layout independently of the C address walk.
    u=words.reshape(len(e),8,3,128)
    values=np.empty_like(u,dtype='<f4')
    values[:,:,:2]=np.ldexp(u[:,:,:2].view('<i2').astype('<f4'),e[:,None,None,None])
    other=u[:,:,2]
    if mode==1:need(not np.any(other&0x4000),'index payload in BF16')
    values[:,:,2]=((other.astype('<u4')&0xbfff)<<16).view('<f4')
    return values.reshape(len(e),3072)


def expanded_check(w,e,mode,target,x=None):
    sha=hashlib.sha256()
    if x is not None:
        t=x.astype('d')
        result=np.empty((len(t),2304),'d')
    for j in range(0,len(e),32):
        block=tile(w[j:j+32],e[j:j+32],mode)
        sha.update(block)
        if x is not None:result[:,j:j+32]=t@block.astype('d').T
    block.fill(0)
    need(sha.hexdigest()==target['flat'],'decoded target')
    if x is not None:return result


def reader_checks(o,input_ids,lib,ref,products):
    mode=o.mode
    name=writer.STATES[o.pos]
    for i,s in enumerate(writer.holder.SITES):
        target=ref['sites'][s]['states'][name]
        key=s+'.'+name
        first=key not in products
        w,e=o.w[i],o.e[i]
        exact=expanded_check(w,e,mode,target['decoded'],input_ids if first else None)
        if first:
            before=(digest(w),digest(e),digest(input_ids))
            results=[]
            for n in SIZES:
                y=dot(lib,w,e,mode,input_ids[:n])
                err=float(np.linalg.norm(y.astype('d')-exact[:n])/np.linalg.norm(exact[:n]))
                need(err<1e-5,'high precision deviation')
                results.append([n,digest(y).hex(),err])
            need(before==(digest(w),digest(e),digest(input_ids)),'reader wrote input')
            products[key]=results


def check():
    ref=original()
    api=native()
    reader=library()
    need(api.team()==reader.readers() and api.phase_lanes()==(16 if reader.wide16() else 1),'environment')
    need(not hasattr(api,'admission_test'),'test API')
    params=convert(ref)
    x=fixtures()
    w=writer.holder.read()
    initial=writer.flat(w)
    data=dict(device=platform.machine(),threads=api.team(),lanes=api.phase_lanes(),input=digest(x).hex(),
              modes={},raw=initial)
    baseline=None
    for mode in (2,1):
        o=writer.Owner(api,w,mode,params)
        records={}
        moves=[]
        for j,q in enumerate(boundaries()):
            root=o.move(q)
            o.check()
            if q>=0:
                pack_metadata(o,ref)
                reader_checks(o,x,reader,ref,records)
            moves.append([q,root.hex()])
            if j%20==0:print(MIX[mode],j,file=sys.stderr,flush=True)
        stamps=[(k,[(n,s) for n,s,_ in a]) for k,a in sorted(records.items())]
        if baseline is None:baseline=stamps
        need(len(records)==24 and stamps==baseline and initial==writer.flat(w),'decoded equality or return')
        data['modes'][MIX[mode]]=dict(changes=moves,products=records,storage=o.bytes(),exit=writer.flat(w))
        del o
    return data


if __name__=='__main__':
    need(sys.argv[1:]==['--stream'],'input')
    print(json.dumps(check(),sort_keys=True,indent=1,allow_nan=False))
