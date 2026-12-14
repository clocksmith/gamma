"""Size and provenance test. No model call or coding of a deployed projection."""
import json,sys,time,torch
import numpy as np
from pathlib import Path
import experiment as ex
from provider import keys,label,provisioned
from fourth import DIMS,SHAPES,PARTS,RAW,read_raw,pack,unpack
from codec import require,digest

def known(s):return json.loads(Path(s).read_bytes())
def stamp(x):return digest(x).hex()
def bias(pipe):
    initial=known('../peft_live/receipts/start.json')['projection']
    source=provisioned(True) if not pipe else None
    out=[]
    for k in keys(True):
        h,w=SHAPES[k]
        expected=initial[label(k)]
        require([h,w]==expected['shape']==[384,2304],'dimensions')
        raw=sys.stdin.buffer.read(2*h*w) if pipe else next(source)
        x=(np.frombuffer(raw,'<u2').reshape(h,w).astype('<u4')<<16).view('<f4')
        start=x.astype('<f2')
        require(np.isfinite(start).all(),'conversion')
        scale=np.max(abs(x),axis=1,keepdims=True)
        scale[scale==0]=1
        scale/=16384
        codes=np.floor(x/scale+np.float32(.5)).astype('<i2')
        require(stamp(codes)==expected['code_sha'] and stamp(scale)==expected['scale_sha'],'same projection')
        out.append(dict(key=label(k),dimensions=[h,w],raw=stamp(raw),initial=stamp(start),**expected))
    require(len(out)==24 and (not pipe or not sys.stdin.buffer.read(1)),'source length')
    return out

def measure(pipe):
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    begin=time.perf_counter()
    extras=bias(pipe)
    old=known('../native_gauge/measured/projections.json')
    base={a['key']:a for a in old+extras}
    require(len(base)==144 and all(base[label(k)]['dimensions']==list(shape)
            for k,shape in SHAPES.items()),'registry')
    words=sum(h*w for h,w in SHAPES.values());strips=sum((h+63)//64 for h,w in SHAPES.values())
    before=time.perf_counter()
    data,proof=read_raw()
    start=time.perf_counter()
    (method,body),record=ex.compare(data,9,PARTS,4,include_zstd=False,generic=False)
    require(method==7,'method')
    pkt=pack(data,body)
    done=time.perf_counter()
    require(unpack(pkt)==data,'recovery')
    back=time.perf_counter()
    prev=sum(known(f'../factor_entropy/measured/{i}.json')['framed'] for i in (1,2,6))
    total=prev+len(pkt)
    adapter=dict(index=9,source=proof,input_sha=stamp(data),source_bytes=RAW,records=record,
                 body_sha=stamp(pkt),framed=len(pkt))
    used=total+strips*133
    now=time.perf_counter()
    require(now-begin<1200 and ex.rss()<5*2**30,'budget')
    return dict(projections=extras,words=words,strips=strips,total=total,adapter=adapter,
       gross=used,available=words//8,pass_size=8*used<=words,remaining=words//8-used,
       source_s=before-begin,adapter_s=start-before,prepare_s=done-start,recover_s=back-done,
       elapsed_s=now-begin,rss=ex.rss(),numpy=np.__version__,torch=str(torch.__version__))
if __name__=='__main__':
    require(sys.argv[1:] in ([],['--pipe']),'use --pipe or local MODEL')
    print(json.dumps(measure(bool(sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
