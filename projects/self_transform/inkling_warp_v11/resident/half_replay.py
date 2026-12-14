"""Matrix-only measurement of conventional half-precision stacking, apart from the resident model."""
import sys,json,resource,time,os
from pathlib import Path
import numpy as np
import independent_fields as ref
from schedule import schedule,SITES,GROUPS,STATES

def matrix(directory,i):
    doc=json.loads((directory/'manifest.json').read_text())
    x=doc['tensors'][f'model.layers.{SITES[i]}.self_attn.o_proj.linear.weight']
    parts=[]
    for r in x.get('spans',[x]):
        s=doc['shards'][r.get('shard',r.get('shardIndex'))]
        with open(directory/s['filename'],'rb') as f:
            f.seek(r['offset']);parts.append(f.read(r['size']))
    raw=np.frombuffer(b''.join(parts),'<u2').astype('<u4')<<16
    w=raw.view('<f4').reshape(x['shape']).astype('<f2')
    ref.check(ref.sha(w)==ref.HALF[i],'start')
    return w

def add(w,factors,sign):
    u,v=factors
    for start in range(0,len(w),96):
        chunk=w[start:start+96]
        # Explicit float64 four-term sum. One rounding on the half-precision write.
        y=np.zeros(chunk.shape,'<f8')
        for k in range(4):
            y+=np.multiply(u[start:start+96,k,None],v[k,None,:],dtype=np.float64)
        if sign==-1:np.negative(y,out=y)
        y+=chunk
        np.copyto(chunk,y,casting='unsafe')

def test():
    start=time.monotonic()
    original=[matrix(Path(os.environ['MODEL']),i) for i in (0,1)]
    adapters={}
    for k,g in GROUPS.items():
        path=Path('reference')/g
        raw=(path/'svd_lora.f32').read_bytes()
        ref.check(ref.sha(raw)==json.loads((path/'locked.json').read_text())['svd_lora'],'weights')
        z=np.frombuffer(raw,'<f4').reshape(2,-1)
        adapters[k]=[(a[4*3072:].reshape(2304,4),a[:4*3072].reshape(4,3072)) for a in z]
    def canonical(w,dest):
        for j in (0,1):
            w[j][:]=original[j]
            for task in dest:add(w[j],adapters[task][j],1)
    def hashes(w):return [ref.sha(x) for x in w]
    refs={}
    w=[v.copy() for v in original]
    for seq in sorted(set(STATES)):
        canonical(w,seq);refs[seq]=hashes(w)
    assert refs['']==list(ref.HALF)
    reference_s=time.monotonic()-start
    out=[]
    for kind in ['naive','backup']:
        canonical(w,'')
        for block in schedule():
            for e in block['events']:
                tick=time.perf_counter_ns()
                origin,dest=e['origin'],e['dest']
                k,=set(origin)^set(dest)
                if kind=='backup':canonical(w,dest)
                else:
                    for i in (0,1):add(w[i],adapters[k][i],1 if k in dest else -1)
                mid=time.perf_counter_ns()
                sha=hashes(w)
                stop=time.perf_counter_ns()
                row=dict(mode=kind,index=e['index'],dest=dest,sha=sha,arithmetic_ns=mid-tick,hash_ns=stop-mid,
                         match=sha==refs[dest])
                if not dest:
                    row['different']=sum(int(np.count_nonzero(a.view('<u2')!=b.view('<u2'))) for a,b in zip(w,original))
                    row['max_abs']=max(float(np.max(np.abs(a.astype('<f4')-b))) for a,b in zip(w,original))
                if kind=='backup':ref.check(row['match'],'backup')
                out.append(row)
    result=dict(steps=out,states=refs,backup_bytes=sum(a.nbytes for a in original),
                reference_s=reference_s,total_s=time.monotonic()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return result
if __name__=='__main__':print(json.dumps(test(),allow_nan=False,indent=2))
