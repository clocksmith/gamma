"""Fit on teacher factor products. Freeze serialized instructions before testing the inverse."""
from __future__ import annotations
from pathlib import Path
import ctypes as c
import time,os,json,sys
import numpy as np
from span import pack,exact_target,REF
from grouping import partition,refine,axes,AXES,H,W
import reference as ref
import cell_codec as code
from program12 import GRID,sha,anchors
from handoff import need,receive
HOME=Path(os.environ.get('CWORK','.'))


def fitter():
    f=c.CDLL(str((HOME/'cells.so').resolve())).fit_cell
    f.argtypes=[c.c_void_p,c.c_void_p,c.c_int,c.c_int,c.c_int,c.c_void_p,c.c_void_p]
    f.restype=c.c_int
    return f


def solve(data,f,step,just):
    xy,d=data
    n=len(xy)
    need(xy.shape==d.shape==(n,2) and xy.flags.c_contiguous and d.flags.c_contiguous and
         xy.dtype==np.int32 and d.dtype==np.float64,'inputs')
    solution=np.zeros((5,5),'i4')
    errors=np.zeros(5,'f8')
    rc=f(xy.ctypes.data,d.ctypes.data,n,step,int(just),solution.ctypes.data,errors.ctypes.data)
    need(rc==0,'fit driver')
    return solution,errors


def gather(w,d,r,col,axis,m):
    a,b=axes(axis)
    x,v=ref.codes(w[:,a])
    y,u=ref.codes(w[:,b])
    z=r[:,None]*m+col[None,:]
    good=v&u
    invalid=np.where(~good)
    idx=np.nonzero(good)
    orig=float((d[invalid[0],a[invalid[1]]]**2+d[invalid[0],b[invalid[1]]]**2).sum())
    label=z[idx]
    order=np.argsort(label,kind='stable')
    j=idx[0][order],idx[1][order]
    codes=np.column_stack((x[j],y[j])).astype('i4')
    delta=np.column_stack((d[j[0],a[j[1]]],d[j[0],b[j[1]]]))
    bins=np.bincount(label,minlength=m*4)
    total=np.r_[0,bins.cumsum()]
    cells=[(codes[s:e],delta[s:e]) for s,e in zip(total[:-1],total[1:],strict=True)]
    return cells,orig,int((~good).sum())


def shift(cells):
    n=np.array([len(x) for _,x in cells],dtype='i8')
    s=np.array([x.sum(0) for _,x in cells])
    avg=s/np.maximum(1,n[:,None])
    ex=(1<<np.arange(10))[:,None,None]
    r=np.sign(avg)*np.floor(np.abs(avg)/ex+.5)
    off=np.clip(r,-2048,2047)*ex
    gain=((2*s-n[:,None]*off)*off).sum((1,2))
    return int(np.argmax(gain)),gain.tolist()


def measure(fn,w,k,A,B,d,axis,m):
    begin=time.perf_counter()
    r,z,clusters=partition(A,B,k,axis,m)
    set_,fixed,skip=gather(w,d,r,z,axis,m)
    exp,gain=shift(set_)
    ready=time.perf_counter()
    scores=[solve(batch,fn,exp,m==10) for batch in set_]
    codes,losses=zip(*scores,strict=True)
    by_mode=np.stack(codes).reshape(4,m,5,5)
    sse=np.sum(losses,axis=0)+fixed
    energy=float(np.sum(d**2))
    need(abs(energy-max(gain)-sse[0])<1e-9*energy,'shift')
    need(m==10 or sse[3]<=min(sse[:3])+1.e-9*energy,'nesting')
    target={}
    stop=time.perf_counter()
    rows={}
    for mode in ([5] if m==10 else range(5)):
        scope=0 if mode==5 else mode
        cell=code.section(k,axis,mode,exp,r,z,by_mode[:,:,scope])
        q=ref.describe(w,cell,d)
        need(skip==q['skip'] and abs(q['cost']-sse[scope])<1.e-9*energy,'independent error')
        q['gain']=1-q['cost']/energy
        q['sha']=sha(cell.wire()).hex()
        q['active']=[int(x) for x in (by_mode[:,:,scope,:3]!=0).sum((0,1))]
        label=code.MODES[mode]
        rows[label]=q
        target[label]=cell
    return target,dict(site=k,axis=AXES[axis],energy=energy,labels=m,clusters=clusters,
             shift=exp,offset_gains=gain,answers=rows,fixed=fixed,
             clock=[ready-begin,stop-ready,time.perf_counter()-stop])


def put(directory,name,raw):
    need(len(raw)==code.SIZE,'wire')
    with (directory/(name+'.bin')).open('xb') as out:out.write(raw)
    return sha(raw).hex()


def run():
    need(len(sys.argv)==3,'specify domain and new output dir')
    info=json.loads(Path(sys.argv[1]).read_text())
    out=Path(sys.argv[2])
    out.mkdir()
    fn=fitter()
    mats=receive(sys.stdin.buffer,info)
    need(anchors(mats)==info['sha'],'checkpoint')
    for family in ('teacher','rank4'):
        programs={}
        compact={}
        for site,A,B in pack(family):
            weights=mats[site]
            d,t,n=exact_target(A,B)
            status,x,y=refine(A,B)
            compact[site]=x,y
            print(json.dumps(dict(kind='baseline',family=family,site=site,source=REF[family],
                                  grid=sha(memoryview(t).cast('B')).hex(),**status)),flush=True)
            for axis,h in enumerate(AXES):
                for m in (8,10):
                    values,row=measure(fn,weights,site,A,B,d,axis,m)
                    for key,p in values.items():
                        programs.setdefault('-'.join((family,h,key)),[]).append(p)
                    print(json.dumps(dict(kind='fit',family=family,**row),allow_nan=False),flush=True)
                    print(family,site,h,m,round(sum(row['clock']),3),flush=True,file=sys.stderr)
        group={family+'-q2':put(out,family+'-q2',code.q2packet(compact))}
        for name,v in programs.items():
            raw=code.frame(v)
            need(code.read(raw)==tuple(v),'packet')
            group[name]=put(out,name,raw)
        print(json.dumps(dict(kind='packets',family=family,sha=group)),flush=True)
    need(anchors(mats)==info['sha'],'training mutation')


if __name__=='__main__':run()
