"""Measure complete arithmetic histories. The source is consumed in short tiles."""
import ctypes as c
import sys,os,time,hashlib,resource,json,platform
from pathlib import Path
import numpy as np
from cross import LABELS,reference,TAGS
from live import packets,require,LAYERS,tag

HERE=Path(__file__).resolve().parent
TILE=16
STEPS=json.loads((HERE/'../narrow_merge/schedule.json').read_bytes())
PATH=np.array([tag(k) for k in STEPS],'<u4')
require(PATH.shape==(100,) and len(set(STEPS))==16 and not PATH[-1],'schedule')


def digest(data):return hashlib.sha256(memoryview(data).cast('B')).hexdigest()


def kernel():
    q=c.CDLL(os.environ['TRAJECTORY_LIB'])
    p=c.c_void_p
    q.trajectory.argtypes=[p,p,c.c_uint,c.c_uint,c.c_uint,p,p,p,p,p,p,p]
    q.trajectory.restype=c.c_int
    return q.trajectory


def addr(x):
    require(x.flags.c_contiguous and x.flags.aligned,'repr')
    return x.ctypes.data


def sweep(test):
    proc=kernel()
    f,fhash=packets()
    require(f.shape==(4,3,21504) and f.dtype=='<f4','factors')
    sample=np.empty((12,100,3072),'<u4')
    matrix1=np.empty((2,16,TILE,3072),'<u2')
    matrix2=np.empty((2,16,TILE,3072),'<f4')
    state1=np.empty((6,TILE,3072),'<u2')
    state2=np.empty((6,TILE,3072),'<f4')
    start=time.monotonic()
    cases=0
    report={}
    for site,layer in enumerate(LAYERS):
        hist=np.zeros((12,100,3),'<u8')
        direct=[[hashlib.sha256() for j in range(16)] for m in range(4)]
        final=[hashlib.sha256() for j in LABELS]
        samples={}
        for row in range(0,TILE if test else 2304,TILE):
            if test:
                rng=np.random.default_rng(419+site)
                w=rng.integers(0,0x3f81,size=(TILE,3072),dtype='<u2')
                w[:,::2]|=0x8000
                w[:,:8]=[0,32768,1,32769,0x3f80,0xbf80,0x3923,0x4a]
            else:w=np.frombuffer(sys.stdin.buffer.read(6144*TILE),'<u2').reshape(TILE,3072)
            check=row in (0,1136,2288)
            rc=proc(addr(w),addr(f),site,row,TILE,addr(PATH),addr(matrix1),addr(matrix2),
                    addr(state1),addr(state2),addr(hist),addr(sample) if check else None)
            require(rc==0,'trajectory '+str((site,row,rc)))
            if check:
                for i,v in enumerate(reference(w[0],f[:,site],row,STEPS)):
                    require(np.array_equal(sample[i//100,i%100],v),str((site,row,i//100,i%100)))
                samples[row]=digest(sample)
                cases+=sample.size
            for vec,refs in zip((*matrix1,*matrix2),direct,strict=True):
                for block,h in zip(vec,refs,strict=True):h.update(memoryview(block).cast('B'))
            for block,h in zip((*state1,*state2),final,strict=True):h.update(memoryview(block).cast('B'))
        refs={}
        for j in range(16):
            key=''.join(x for k,x in enumerate(TAGS) if j>>k&1)
            refs[key]=[table[j].hexdigest() for table in direct]
        out={}
        for arm,rows,seen in zip(LABELS,hist,final,strict=True):
            records=[[int(n),int(k),float(np.uint32(error).view('<f4'))] for n,k,error in rows]
            out[arm]=dict(last=seen.hexdigest(),records=records)
        report[layer]=dict(direct=refs,trajectories=out,samples=samples)
        if not test:print('checked',layer,round(time.monotonic()-start,1),file=sys.stderr,flush=True)
    require(test or not sys.stdin.buffer.read(1),'trailing bytes')
    return dict(arch=platform.machine(),tile=TILE,sites=report,order=STEPS,factors=fhash,spot=cases,
                synthetic=test,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                numpy=np.__version__,elapsed=time.monotonic()-start)


if __name__=='__main__':
    require(sys.argv[1:] in (['--fixture'],['--stream']),'mode')
    print(json.dumps(sweep(sys.argv[-1]=='--fixture'),allow_nan=False,sort_keys=True,separators=(',',':')))
