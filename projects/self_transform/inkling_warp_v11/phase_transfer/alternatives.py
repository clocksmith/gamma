"""Alternative native intensity assignment and packed-classifier baseline."""
import time
import hashlib
import itertools
import struct
import numpy as np
from carrier import convert,spread,collect
from shell import WIDTH,TOP,need,fp
from actor import rows_hash,valid
from turns import sha,states_of,SLOTS
from train_turns import problem,assemble,objective,feedback,backtrain
from foldcode import BANK

K=56
D=WIDTH
Y=3168
MAX=1<<22
BASE4=[tuple(k for k in range(8) if (i&k).bit_count()%2==b)
       for i in range(1,8) for b in (0,1)]
APPEND=next(f for f in itertools.combinations(range(8),4) if f not in BASE4)
PLAN=tuple(BASE4+[APPEND,tuple(k for k in range(8) if k not in APPEND)])
SELECT=np.array(PLAN,dtype='u1')
WEAK=np.array([[i for i in range(8) if i not in ls] for ls in PLAN],dtype='u1')
need(len(set(PLAN))==16 and np.array_equal(np.bincount(SELECT.ravel()),np.full(8,8)))
SELECT.flags.writeable=WEAK.flags.writeable=False
# All projection entries use the same power-of-two scale at deployment.
CENTERS=np.zeros((256,8),dtype='<f4')
CENTERS[:len(BANK)]=BANK/512.
CENTERS.flags.writeable=False
BAD=np.full(256,255,dtype='u1')
for i,q in enumerate(PLAN):
    BAD[sum(1<<k for k in q)]=i
BAD.flags.writeable=False


def packet(root,ids,name,data):
    index={'four':0,'bare4':1,'e8':2}[name]
    tag=hashlib.sha256(b'Home-56/'+bytes(ids)+bytes.fromhex(root)).digest()[:20]
    hdr=struct.pack('<4sBBHHH20s',b'C401',1,index,K,D,8,tag)
    need(data.shape==(K,SLOTS) and data.dtype==np.uint8 and (name!='e8' or data.max()<len(BANK)))
    raw=data.tobytes()
    return hdr+hashlib.sha256(hdr+raw).digest()+raw


def commands(root,ids,name,blob):
    need(type(blob) is bytes and len(blob)==64+K*SLOTS)
    a=np.frombuffer(blob,offset=64,dtype='u1').reshape(K,SLOTS)
    need(blob==packet(root,ids,name,a))
    return a


def split(a):
    n=len(a)
    need(a.dtype==np.uint32 and a.shape==(n,D//2) and a.max()<MAX)
    bits=((a[...,None]>>np.arange(22,dtype='<u4'))&1).astype('u1').reshape(n,SLOTS,88)
    strong=np.packbits(bits[...,:32],axis=-1,bitorder='little').astype('<u2')
    v=bits[...,32:].reshape(n,SLOTS,4,14)@(1<<np.arange(14,dtype='<u2'))
    weak=(v&8191)|((v>>13)<<15)
    return TOP-1-strong,weak


def code4(strong,weak,u):
    n=len(u)
    r=np.empty((n,SLOTS,8),dtype='<u2')
    idx=u>>4
    signed=strong|((((u[...,None]>>np.arange(4,dtype='u1'))&1).astype('<u2'))<<15)
    np.put_along_axis(r,SELECT[idx],signed,axis=-1)
    np.put_along_axis(r,WEAK[idx],weak,axis=-1)
    return r.reshape(n,D)


def inverse4(out):
    n=len(out)
    w=out.reshape(n,SLOTS,8)
    ids=np.packbits((w&32767)>=TOP-256,axis=-1,bitorder='little').reshape(n,SLOTS)
    idx=BAD[ids]
    need(idx.max()<16)
    s=np.take_along_axis(w,SELECT[idx],axis=-1)
    v=np.take_along_axis(w,WEAK[idx],axis=-1)
    need((s&32767).max()<TOP and (v&32767).max()<8192)
    strong=(TOP-1-(s&32767)).astype('u1')
    weak=(v&8191)|((v>>15)<<13)
    cmd=(idx<<4)|((s>>15)@np.array([1,2,4,8],'<u2')).astype('u1')
    bits1=np.unpackbits(strong,axis=-1,bitorder='little')
    bits2=((weak[...,None]>>np.arange(14,dtype='<u2'))&1).reshape(n,SLOTS,56)
    bits=np.concatenate((bits1,bits2),axis=-1).reshape(n,D//2,22)
    a=bits@(1<<np.arange(22,dtype='<u4'))
    return a,cmd


def naked4(cmd):
    out=np.zeros((*cmd.shape,8),'<f4')
    signs=1.-2.*((cmd[...,None]>>np.arange(4,dtype='u1'))&1)
    np.put_along_axis(out,SELECT[cmd>>4],signs/256.,axis=-1)
    return out.reshape(len(cmd),D)


def dot_weights(s,name,cmd):
    if name=='four':
        return fp(code4(*split(s),cmd))
    if name=='e8':
        return CENTERS[cmd].reshape(len(cmd),D)
    need(name=='bare4')
    return naked4(cmd)


def fit(x,y,s,name,lam):
    n=len(s)
    start=time.monotonic()
    config=problem(x,y,n,lam)
    h,target,ideal,_,U,pen=config
    if name=='four':
        tab=np.empty((n,SLOTS,256,8),'<f4')
        strong,weak=split(s)
        for k in range(256):
            tab[:,:,k]=fp(code4(strong,weak,np.full((n,SLOTS),k,'u1'))).reshape(n,SLOTS,8)
    else:
        if name=='e8':
            centers=CENTERS[:len(BANK)]
        else:
            u=np.tile(np.arange(256,dtype='u1')[:,None],(1,SLOTS))
            centers=naked4(u)[:,:8]
        tab=np.broadcast_to(centers,(n,SLOTS,*centers.shape))
    values=tab.astype('<f8')
    values/=(np.mean(values*values)**.5)
    cmd=feedback(values,ideal,U)
    def score():
        return objective(assemble(values,cmd),h,target,pen)
    loss=[score()]
    sweeps=[]
    for rev in (True,False):
        sweeps.append(backtrain(values,cmd,config,rev))
        loss.append(score())
        need(loss[-1]<=loss[-2]*(1+1e-11))
    return cmd,dict(loss=loss,sweeps=sweeps,training_table_bytes=values.nbytes,seconds=time.monotonic()-start)


def pack_row(start,u):
    field=convert(start)[0]
    row=np.zeros((len(start),D*2),'u1')
    row[:,:Y]=field
    row[:,Y:Y+SLOTS]=u
    return row.view('<u2')


def plain_row(words,cmd,name):
    if name=='e8':
        return pack_row(words,cmd)
    need(name=='four')
    return code4(*split(states_of(words)),cmd)


def restored(words,name):
    if name=='e8':
        w=words.view('u1')
        need(not np.any(w[:,Y+SLOTS:]))
        field=np.ascontiguousarray(w[:,:Y])
        u=w[:,Y:Y+SLOTS].copy()
    else:
        state,u=inverse4(words)
        field=collect(state)
    base,_=convert(field,rev=True)
    return base,u


def action(words,ids,root,key,name,active,wire=None):
    start=time.perf_counter_ns()
    valid(words,ids)
    install=wire is not None
    need(name in ('four','e8') and len(ids)==K and rows_hash(words,ids)==(root if install else active))
    # One pass planned and hashed, then a new pass applied. In either direction
    # this comparator permits all selected rows as temporary workspace.
    def compute():
        src=words[list(ids)]
        if install:
            need(sha(wire)==key)
            result=plain_row(src,commands(root,ids,name,wire),name)
            need(sha(result)==active)
        else:
            result,u=restored(src,name)
            origin=sha(result)
            recovered=packet(origin,ids,name,u)
            need(origin==root and sha(recovered)==key)
        return result
    compute()
    end1=time.perf_counter_ns()
    words[list(ids)]=compute()
    end2=time.perf_counter_ns()
    new=rows_hash(words,ids)
    need(new==(active if install else root))
    end3=time.perf_counter_ns()
    return dict(install=install,preflight=end1-start,commit=end2-end1,verify=end3-end2,
                elapsed=end3-start,output=new,program=key,return_sha=None if install else key)
