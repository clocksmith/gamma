"""Read exactly four provisioned, pinned shards. Keep just the three live arrays of interest."""
from __future__ import annotations
import hashlib,json,sys
from pathlib import Path
import numpy as np

BASE='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
SITES=(11,17,23)
PARTS=(16,21,22,27)
SHAPE=(2304,3072)
GRID=8388608

def require(x,why):
    if not x:raise ValueError(why)


def spec(file):
    original=Path(file).read_bytes()
    require(hashlib.sha256(original).hexdigest()==BASE,"wrong revision")
    m=json.loads(original)
    require(m["hashAlgorithm"]=="blake3","manifest")
    segments={}
    for k in SITES:
        v=m['tensors'][f'model.layers.{k}.self_attn.o_proj.linear.weight']
        require(tuple(v["shape"])==SHAPE and v["dtype"]=="BF16","tensor")
        start=0
        for q in v.get("spans",[v]):
            j=q.get("shardIndex",q.get("shard"))
            n=q["size"]
            require(n%2==0 and q["offset"]%2==0,"alignment")
            segments.setdefault(j,[]).append((k,start//2,q["offset"],n//2))
            start+=n
        require(start==v["size"]==14155776,"length")
    require(tuple(sorted(segments))==PARTS,"shard order")
    return m,segments


def read(file,reader):
    from blake3 import blake3
    m,segments=spec(file)
    # A single pass through each source. No access to the source after the load.
    w={i:np.empty(SHAPE,dtype='<f4') for i in SITES}
    for j in PARTS:
        sh=m["shards"][j]
        buf=reader(sh["filename"],sh["size"])
        require(len(buf)==sh["size"] and blake3(buf).hexdigest()==sh["hash"],"bad input")
        for i,at,offset,n in segments[j]:
            lane=w[i].view('<u2').reshape(-1,2)[at:at+n]
            lane[:,0]=0
            lane[:,1]=np.frombuffer(buf,dtype='<u2',offset=offset,count=n)
        del buf
    return w


def opening(file):
    if str(file)=='-':raise ValueError("specify a manifest path")
    here=Path(file).parent
    return read(file,lambda name,n:(here/name).read_bytes())


def stream(file):
    x=read(file,lambda name,n:sys.stdin.buffer.read(n))
    require(sys.stdin.buffer.read(1)==b"","trailing bytes")
    return x


def inspect(matrix):
    import program12 as cl
    answer={}
    for site,w in matrix.items():
        require(np.isfinite(w).all(),"nonfinite")
        code=w.view('<u4')
        q=w*GRID
        ok=(np.abs(w)<2)&(np.trunc(q)==q)&(code!=0x80000000)
        total=float(np.square(w,dtype=np.float64).sum())
        all_axes=[]
        for k,mask in enumerate((1,64,128)):
            a,b=cl.planes(k)
            require(np.array_equal(b,a^mask),"pairing mismatch")
            exempt=~ok | ~ok[:,np.arange(3072)^mask]
            heads=exempt.reshape(2304,24,128).sum((0,2)).tolist()
            missed=int(exempt.sum())
            require(missed==sum(heads)==2*int((~(ok[:,a]&ok[:,b])).sum()),"bad count")
            excluded=np.square(w[exempt],dtype=np.float64).sum()
            all_axes.append(dict(axis=k,toggle=mask,eligible_pairs=(w.size-missed)//2,excluded_words=missed,
                             excluded_heads=heads,excluded_fraction=missed/w.size,excluded_energy=float(excluded/total)))
        answer[site]=dict(words=w.size,word_sha=hashlib.sha256(memoryview(w).cast("B")).hexdigest(),
                  off=int((~ok).sum()),zero=int((code==0).sum()),negative_zero=int((code==0x80000000).sum()),
                  extreme=int((np.abs(w)>=2).sum()),subgrid=int(((np.abs(q)<1)&(q!=0)).sum()),
                  max_abs=float(np.abs(w).max()),energy=total,axes=all_axes)
    return dict(sha=cl.anchors(matrix),manifest=BASE,matrices=answer)


if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in ('files','stream'),"files|stream MANIFEST")
    m=(stream if sys.argv[1]=='stream' else opening)(sys.argv[2])
    print(json.dumps(inspect(m),sort_keys=True,indent=1,allow_nan=False))
