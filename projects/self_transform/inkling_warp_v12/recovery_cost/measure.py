"""Independent count of exact live-output preimages, conditional on the shifts."""
import ctypes as c,os,sys,hashlib,json
import numpy as np
from pathlib import Path
import control as ctrl
from control import BF,check

HERE=Path(__file__).resolve().parent
C=len(BF)
KINDS=('bf16','fp16')


def call():
    d=c.CDLL(os.environ['COUNTER'])
    u=lambda t:np.ctypeslib.ndpointer(dtype=t,flags='C_CONTIGUOUS,ALIGNED')
    d.recount.argtypes=[u('<u2'),u('<f4'),c.c_size_t,c.c_int,u('<u2'),u('<u8')]
    d.recount.restype=c.c_int
    return d


def count(dll,x,d,j,totals):
    check(x.shape==d.shape and totals.shape==(C+1,),'layout')
    out=np.empty_like(x)
    check(dll.recount(x,d,x.size,j,out,totals)==0,'invalid arithmetic')
    return out


def selftest(api):
    original=(BF>>16).astype('<u2')
    n=0
    collisions=0
    for shift in [0.,-0.,*(
        sign*s for sign in [1,-1] for s in [2**-149,2**-133,2**-126,2**-40,
        2**-25,2**-24,2**-15,2**-14,2**-10,.00671,.03125,.333333,1.])]:
        offsets=np.full(C,shift,'<f4')
        val=ctrl.forward(BF.view('<f4'),offsets)
        for j in range(2):
            target=val.astype('<f2').view('<u2') if j else (ctrl.nearest(val).view('<u4')>>16).astype('<u2')
            totals=np.zeros(C+1,'<u8')
            actual=count(api,original,offsets,j,totals)
            check(np.array_equal(actual,target),'conversion '+str(shift))
            _,size=np.unique(target,return_counts=True)
            freq=np.bincount(size,minlength=C+1)*np.arange(C+1)
            check(np.array_equal(totals,freq),'cell or signed zero')
            n+=C
            collisions+=int(totals[2:].sum())
    return dict(checked=n,non_singleton=collisions,alphabet=C)


def read(p):return json.loads(Path(p).read_bytes())


def run(api):
    reference=read(HERE/'../narrow_merge/direct.json')
    sets=list(reference['sites']['11'])
    models=ctrl.catalogue()
    result={}
    for site in ctrl.SITES:
        raw=sys.stdin.buffer.read(2*ctrl.HEIGHT*ctrl.WIDTH)
        check(hashlib.sha256(raw).hexdigest()==reference['roots'][str(site)],'site')
        x=np.frombuffer(raw,'<u2').reshape(ctrl.HEIGHT,ctrl.WIDTH)
        totals={(t,j):np.zeros(C+1,'<u8') for t in sets for j in range(2)}
        stamp={key:hashlib.sha256() for key in totals}
        for start in range(0,ctrl.HEIGHT,96):
            source=x[start:start+96]
            items={k:ctrl.product(v[site],start,start+96) for k,v in models.items()}
            for t in sets:
                d=np.zeros(source.shape,'<f4')
                for key in t:d+=items[key]
                for j in range(2):
                    z=count(api,source,d,j,totals[t,j])
                    stamp[t,j].update(memoryview(z).cast('B'))
        by_state=result[str(site)]={}
        for t in sets:
            target=by_state[t]={}
            for j,name in enumerate(KINDS):
                h=stamp[t,j].hexdigest()
                check(h==reference['sites'][str(site)][t][name]['ordinary'],'destination')
                q=totals[t,j]
                target[name]=dict(output=h,multiplicities={str(m):int(q[m]) for m in np.flatnonzero(q)})
        del raw,x,source
    check(not sys.stdin.buffer.read(1),'trailing input')
    return result


if __name__=='__main__':
    check(sys.argv[1:] in (['--check'],['--count']),'option')
    cpu=call()
    q=selftest(cpu)
    if sys.argv[1]=='--count':q.update(sites=run(cpu))
    print(json.dumps(q,sort_keys=True,indent=1))
