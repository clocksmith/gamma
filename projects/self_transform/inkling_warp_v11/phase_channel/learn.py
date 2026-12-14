"""Generated calibration and portable calls for variable-width Inkling runs."""
import ctypes as c
import hashlib,json,os,sys,time,resource,statistics
from pathlib import Path
import numpy as np
from reference import need,NAMES
from limits import N,M
P=c.c_void_p
I=c.c_int
lib=c.CDLL(os.environ['PATH_LIB'])
lib.phase_path.argtypes=[I,I,P,I,I,I,P,P,P,P,I]
lib.phase_read.argtypes=[I,I,P,I,I,I,P,P,P]


def paths(kind,h,taps,meta,v,data,write=True,read=False):
    need(v.flags.c_contiguous and v.dtype==np.uint8 and v.ndim==1 and
         meta.flags.c_contiguous and meta.dtype==np.uint32 and meta.shape==(len(meta),4) and
         data.dtype==np.uint8 and data.ndim==1 and data.flags.c_contiguous and
         len(taps)==48 and isinstance(taps,bytes) and h in (16,64),'interface')
    common=(NAMES.index(kind),h,taps,len(meta),len(v),len(data),meta.ctypes.data,v.ctypes.data)
    if read:
        target=np.empty_like(data)
        err=lib.phase_read(*common,target.ctypes.data)
        need(err==0,('extract',err))
        return target
    counts=np.empty(len(meta),'u2')
    need(not write or v.flags.writeable,'write lock')
    err=lib.phase_path(*common,data.ctypes.data,counts.ctypes.data,int(write))
    need(err==0,('path',err))
    return counts


class Draw:
    def __init__(self,label):
        self.seed='Inkling-Numeric-Channel-1/'+label
        self.draw=hashlib.shake_256(self.seed.encode()).digest(8192)
        self.n=0
    def __call__(self,k):
        while True:
            if self.n==len(self.draw):
                self.draw=hashlib.shake_256(self.seed.encode()).digest(2*len(self.draw))
            x=self.draw[self.n];self.n+=1
            if x<256//k*k:return x%k


def generated(section):
    n=128 if section=='fit' else 2048
    r=Draw(section)
    def site(middle):
        if middle and r(2):return 115
        u=7 if r(8) else 2
        return 16*u+r(u)
    meta=np.array([(i*142,142,i*64,64) for i in range(n)],dtype='u4')
    centers=([j%2==0 for j in range(n)] if section=='fit' else [section=='center']*n)
    v=np.fromiter((site(z) for z in centers for _ in range(142)),dtype='u1')
    b=np.fromiter((r(4) for _ in range(64*n)),dtype='u1')
    return meta,v,b


def random_key(r,k,h,current=None):
    def element(i):
        j=i%6
        if j in (0,2):return 1+2*r(2*h)
        if j==1:return 2+4*r(h)
        return 4*r(h)
    allowed=[i for i in range(48) if i%6<3 or k in ('multilevel','coupled')]
    if current is None:
        return bytes(element(i) if i in allowed else 0 for i in range(48))
    v=bytearray(current)
    for _ in range(1+r(6)):
        i=allowed.pop(r(len(allowed)))
        v[i]=element(i)
    return bytes(v)


def learn(k,h,training):
    draw=Draw('fit/'+str(h)+'/'+k)
    minimum=None;trace=[]
    t=time.perf_counter()
    for j in range(96):
        key=random_key(draw,k,h,minimum if j>=32 else None)
        loss=int(paths(k,h,key,*training,write=False).sum())
        if minimum is None or loss<min(trace):minimum=key
        trace.append(loss)
    return dict(trace=trace,taps=minimum.hex(),best=trace.index(min(trace)),seconds=time.perf_counter()-t)


def grade(k,h,r,held):
    key=bytes.fromhex(r['taps'])
    original,sites,data=held
    original_goal=data.copy()
    timings=[]
    for step in range(4):
        output=sites.copy()
        a=time.perf_counter()
        costs=paths(k,h,key,original,output,data)
        b=time.perf_counter()
        decoded=paths(k,h,key,original,output,data,read=True)
        t=time.perf_counter()
        need(np.array_equal(decoded,original_goal) and np.array_equal(data,original_goal),'recovery')
        need((sites>>4==output>>4).all() and (np.abs(sites.astype('i2')-output)<=1).all(),'step')
        need(np.array_equal((sites!=output).reshape(-1,142).sum(1),costs),'count')
        if step and step<4:timings.append([b-a,t-b])
    examples=[dict(j=j,start=sites[j*142:j*142+142].tobytes().hex(),
                  end=output[j*142:j*142+142].tobytes().hex(),
                  word=data[j*64:j*64+64].tobytes().hex()) for j in (0,len(original)-1)]
    return dict(counts=costs.tolist(),total=int(costs.sum()),tests=examples,timers=timings)

def decision(z):
    q=json.loads(Path('limits.json').read_text())['binary']
    n=142*2048
    all_cost={}
    times={}
    for h,arms in z['outcomes'].items():
        all_cost[h]={}
        elapsed=0
        for k,r in arms.items():
            cost=max(a['total'] for a in r['held'])
            amt=(cost*N+n-1)//n+4080*133*8
            all_cost[h][k]=dict(projected=amt,passes=20*amt*q['unit']<=19*q['lower'])
            sec=max(statistics.median(x+y for x,y in a['timers']) for a in r['held'])
            elapsed+=sec*15*N/n
        times[h]=elapsed
    choose=next(((h,k) for h in ('16','64') for k in sorted(('phase','coupled'),
                key=lambda name:all_cost[h][name]['projected']) if all_cost[h][k]['passes']),None)
    return dict(cost=all_cost,seconds=times,selected=choose,needs_speed=choose and times[choose[0]]>14400)

def main():
    t=time.perf_counter()
    need(not Path('trial.json').exists(),'record already exists')
    fit=generated('fit')
    r={str(h):{k:learn(k,h,fit) for k in NAMES} for h in (16,64)}
    with open('frozen.json','x') as f:json.dump(r,f,indent=1)
    for label in ('center','broad'):
        held=generated(label)
        for h,arms in r.items():
            for k,row in arms.items():
                row.setdefault('held',[]).append(grade(k,int(h),row,held))
                print(h,k,label,row['held'][-1]['total'],flush=True)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    record=dict(outcomes=r,seconds=time.perf_counter()-t,rss=rss)
    need(record['seconds']<3600 and rss<6*2**30,'ceiling')
    record['decision']=decision(record)
    with open('trial.json','x') as f:json.dump(record,f,indent=1)
    print(json.dumps(record['decision']))

if __name__=='__main__':main()
