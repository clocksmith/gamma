"""Independent packed-state hashes. Enumerate all 16 active sets per 32-row leaf.
This offline verifier can store a local comparison tile. The live mover cannot.
"""
from __future__ import annotations
import hashlib,json,sys
from collections import Counter
import numpy as np
import oracle as ref

need=ref.need
SPAN=512


def pack(q,tag,where,stream):
    marked=q.astype('<u2')
    marked[where] &= 32767
    bits=np.zeros(int(where.sum()),dtype='<u2')
    bits[:len(stream)]=stream
    marked[where]|=bits<<15
    # Read coordinates as a signed 15-bit integer only in the admitted spans.
    x=marked.view('<i2').astype('i4')
    x[where]=((x[where]+16384)%32768)-16384
    need(np.array_equal(x,q) and np.array_equal(marked[where]>>15,bits),'round trip')
    need(np.array_equal(where,np.arange(6).repeat(SPAN)[None,:]==(tag[:,None]>>5)),'directory')
    return marked


def one_site(site,name,tab,adapters):
    observed=ref.read('../integer_bridge/grouped.json')['sites'][name]
    source=hashlib.sha256()
    steps=hashlib.sha256()
    tags=hashlib.sha256()
    effective={k:hashlib.sha256() for k in ref.MASKS}
    stored={k:hashlib.sha256() for k in ref.MASKS}
    ledger=[]
    chosen=Counter()
    for start in range(0,ref.N,ref.STEP):
        w=np.frombuffer(sys.stdin.buffer.read(2*ref.STEP*ref.D),'<u2').reshape(ref.STEP,ref.D)
        source.update(w)
        x=ref.floats(w).astype('d')
        e=np.ceil(np.log2(np.max(abs(x),axis=1)/24576.)).astype('i1')
        need(e.min()>=ref.LOW and e.max()<=ref.HIGH,'row scale')
        steps.update(e)
        scale=np.ldexp(1.,e[:,None])
        q=np.rint(x/scale).astype('i4')
        f=ref.delta(adapters,site,start)
        shifts={k:np.rint(d.astype('d')/scale).astype('i4') for k,d in f.items()}
        fields=tab[(e-ref.LOW)[:,None],w].reshape(-1,2)
        fields=fields[fields[:,0]!=0]
        p=np.arange(15,dtype='u2')
        bits=((fields[:,1,None]>>p)&1)[p<fields[:,0,None]]
        states={k:q+sum(shifts[j] for j in k) for k in ref.MASKS}
        lo=np.minimum.reduce(list(states.values()))
        hi=np.maximum.reduce(list(states.values()))
        need(lo.min()>=-32768 and hi.max()<=32767,'int16')
        ok=((lo>=-16384)&(hi<=16383)).reshape(ref.STEP,6,SPAN).all(2)
        first=ok.argmax(1)
        found=ok.any(1)
        cap=int(found.sum())*SPAN
        active=found & ((np.cumsum(found)-1)*SPAN<len(bits))
        first[~active]=6
        tag=((first<<5)+(e-ref.LOW)).astype('u1')
        tags.update(tag)
        chosen.update(first.tolist())
        use=(np.arange(6)[None,:]==first[:,None]).repeat(SPAN,axis=1)
        record=dict(bits=len(bits),capacity=cap,margin=cap-len(bits),marked_rows=int(active.sum()),
                    low=int(lo.min()),high=int(hi.max()),crossings=int(((lo<0)&(hi>=0)&use).sum()))
        ledger.append(record)
        need(cap>=len(bits),('insufficient',name,start,record))
        for k,z in states.items():
            packed=pack(z,tag,use,bits)
            stored[k].update(packed)
            effective[k].update(z.astype('<i2'))
    need(source.hexdigest()==observed['source'] and steps.hexdigest()==observed['shifts'],'source/steps')
    need(sum(r['bits'] for r in ledger)==observed['index_bits'],'same index')
    need(all(v.hexdigest()==observed['targets'][k]['grid'] for k,v in effective.items()),'all grid states')
    return dict(source=source.hexdigest(),steps=steps.hexdigest(),directory=tags.hexdigest(),span_counts=dict(chosen),
                records=ledger,raw={k:h.hexdigest() for k,h in stored.items()},
                grid={k:h.hexdigest() for k,h in effective.items()})


def reference():
    tab,_=ref.derive()
    a=ref.adapters()
    result={}
    for i,label in enumerate(ref.SITES):
        out=one_site(i,label,tab,a)
        result[label]=out
        print('verified',label,'margin',min(t['margin'] for t in out['records']),file=sys.stderr,flush=True)
    need(not sys.stdin.buffer.read(1),'extra bytes')
    return result


if __name__=='__main__':
    need(sys.argv[1:]==['--stream'],'mode')
    print(json.dumps(reference(),sort_keys=True,indent=1,allow_nan=False))
