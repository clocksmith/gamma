"""No NumPy arrays of original or installed weights outside the one live allocation."""
import ctypes as c
import hashlib,json,os,resource,sys,time,platform
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
TAGS='HCVD'
LAYERS=('11','17','23')
tick=time.perf_counter_ns


def require(v,message):
    if not v:raise ValueError(message)


def packets():
    names={}
    for line in (HERE/'../float_merge/PLAN.md').read_text().splitlines():
        parts=[p.strip() for p in line.split('|')]
        if len(parts)==5 and parts[1] in set(TAGS):
            names[parts[1]]=parts[2:4]
    factors=np.empty((4,3,21504),'<f4')
    hashes=[]
    for i,tag in enumerate(TAGS):
        path,digest=names[tag]
        with (HERE.parent/path).open('rb') as src:
            header=src.read(16)
            n=src.readinto(factors[i])
            end=src.read(32)
            require(n==258048 and len(end)==32 and not src.read(1),'length')
        h=hashlib.sha256(header)
        h.update(memoryview(factors[i]).cast('B'))
        require(h.digest()==end,'payload checksum')
        h.update(end)
        require(h.hexdigest()==digest,'factor file')
        hashes.append(digest)
    factors.setflags(write=False)
    return factors,hashes


def load_api():
    dll=c.PyDLL(os.environ['LIB_NARROW']+'-live')
    dll.work_size.argtypes=[]
    dll.work_size.restype=c.c_size_t
    dll.change_all.argtypes=[np.ctypeslib.ndpointer(dtype='<u2',shape=(3,2304,3072),flags='C_CONTIGUOUS,ALIGNED,WRITEABLE'),
        np.ctypeslib.ndpointer(dtype='<f4',shape=(4,3,21504),flags='C_CONTIGUOUS,ALIGNED'),
        c.c_uint,c.c_uint,c.c_int,np.ctypeslib.ndpointer(dtype='<f8',shape=(2,),flags='C_CONTIGUOUS,ALIGNED,WRITEABLE')]
    dll.change_all.restype=c.c_int
    return dll


def hashes(values):
    return [hashlib.sha256(memoryview(m).cast('B')).hexdigest() for m in values]


def tag(letters):
    k=sum(1<<TAGS.index(t) for t in letters)
    require(letters==''.join(t for j,t in enumerate(TAGS) if k&(1<<j)),'canonical mask')
    return k


def stream():
    api=load_api()
    baseline=json.loads((HERE/'direct.json').read_bytes())
    path=json.loads((HERE/'schedule.json').read_text())
    expected={'':[baseline['roots'][k] for k in LAYERS]}
    for name in set(path)-{''}:
        expected[name]=[baseline['sites'][k][name]['fp16']['encoded'] for k in LAYERS]
        require(all(expected[name]),'refused state')
    require(len(path)==100 and len(expected)==16 and path[-1]=='','schedule')
    del baseline
    f,artifacts=packets()
    start=tick()
    x=np.empty((3,2304,3072),'<u2')
    addr=x.ctypes.data
    require(sys.stdin.buffer.readinto(x)==x.nbytes and not sys.stdin.buffer.read(1),'input')
    transfer=tick()-start
    require(hashes(x)==expected[''],'root')
    require(not np.shares_memory(f,x),'alias')
    start=tick()
    sample=np.zeros(2,'<f8')
    denied=api.change_all(x,f,0,1,1,sample)
    require(denied>0 and hashes(x)==expected[''],'BF16 refusal')
    refused=tick()-start
    print(json.dumps(dict(event='loaded',roots=expected[''],weights=x.nbytes,active_factors=f.nbytes,
        packets=artifacts,work=api.work_size(),transfer_ns=transfer,refusal_row=denied,
        refusal_ns=refused,code_hash=hashlib.sha256((HERE/'live.c').read_bytes()).hexdigest(),
        platform=platform.system(),cpu=platform.machine(),numpy=np.__version__)),flush=True)
    state=''
    for j,name in enumerate(path):
        begin=tick()
        before=hashes(x)
        require(before==expected[state],'bad current state')
        t=tick()
        sample.fill(0)
        code=api.change_all(x,f,tag(state),tag(name),2,sample)
        require(code==0,'rejected '+str((j,code)))
        u=tick()
        after=hashes(x)
        require(after==expected[name] and x.ctypes.data==addr,'bad destination')
        v=tick()
        print(json.dumps(dict(event='move',index=j,old=state,new=name,input=before,output=after,
            same_address=True,read_ns=t-begin,op_ns=u-t,pre_s=sample[0],write_s=sample[1],verify_ns=v-u,
            wall_ns=v-begin)),flush=True)
        state=name
    print(json.dumps(dict(event='returned',root=hashes(x),rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


if __name__=='__main__':
    require(sys.argv[1:]==['--stream'],'require --stream')
    stream()
