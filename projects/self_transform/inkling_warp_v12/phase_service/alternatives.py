"""Disabled components on the original GS12 path have zero coefficients.

Canonicalize their mode tag for the same kernel and prove equality to the
original decoder before deriving the seven destination digests.
"""
import hashlib,sys,json
from pathlib import Path
import numpy as np
import group_ops as gs
import oracle as o
import pooled
import direct as d

HERE=Path(__file__).resolve().parent
DIR=HERE/'../generation/functions-run'
NAMES=('shift','no-spin','no-wave')


def neutral(raw,mode):
    seq=[]
    for k in gs.decode(raw):
        o.need(k.axis==0 and k.shift==2 and k.mode==mode,'unexpected layout')
        t=gs.Step(k.site,0,3,2,k.rows,k.factors).validate()
        # The pure translation has no turns or sine gains. In wave-only
        # the angle is zero, and in turn-only both wave gains are zero.
        v=np.frombuffer(k.factors,'i1').reshape(192,5)
        if mode in (0,2):o.need(not v[:,0].any(),'turn')
        if mode in (0,1):o.need(not v[:,1:3].any(),'wave')
        o.need(np.array_equal(t.expand(),k.expand()),'coefficient identity')
        seq.append(t)
    out=gs.encode(seq)
    o.need(len(out)==len(raw)==4092,'size')
    return out


def controls():
    return tuple(neutral((DIR/(key+'.bin')).read_bytes(),mode) for key,mode in zip(NAMES,(0,2,1)))


def reference(src):
    menu=controls()
    book={k:gs.decode(v) for k,v in zip('ABC',menu)}
    tab,_=o.derive()
    pinned=o.read(HERE/'../integer_complex/destinations.json')['sites']
    out=dict(packets={k:o.sha(v) for k,v in zip('ABC',menu)},
             original={k:o.sha((DIR/(k+'.bin')).read_bytes()) for k in NAMES},sites={})
    for i,name in enumerate(o.SITES):
        raw=hashlib.sha256()
        scales=hashlib.sha256()
        norm=[0,0]
        results={k:[hashlib.sha256(),hashlib.sha256()] for k in d.ACTIVE}
        for first in range(0,2304,32):
            buf=src.read(32*3072*2)
            raw.update(buf)
            w=np.frombuffer(buf,'<u2').reshape(32,3072)
            e,h,_,base,_=pooled.pooled(w,tab)
            scales.update(e)
            states={'':base.astype('i8')}
            for k in d.ACTIVE:
                if k:states[k]=d.edit(states[k[:-1]],book[k[-1]][i],first,h*d.F,norm)
                words=states[k].astype('<i2')
                results[k][0].update(words)
                results[k][1].update(hashlib.sha256(words).digest())
        o.need(norm[0]>=-32768 and norm[1]<=32767,'intermediate')
        pairs={k:{'flat':a.hexdigest(),'tree':b.hexdigest()} for k,(a,b) in results.items()}
        r=pinned[name]
        o.need(raw.hexdigest()==r['source'] and scales.hexdigest()==r['exponents'],'source')
        o.need(all(pairs[''][k]==r['results']['inside'][''][k] for k in ('flat','tree')),'idle')
        out['sites'][name]=dict(source=raw.hexdigest(),exponents=scales.hexdigest(),extrema=norm,
                                results={'inside':pairs})
        print(name,norm,file=sys.stderr,flush=True)
    o.need(not src.read(1),'trailing bytes')
    return out


if __name__=='__main__':
    o.need(sys.argv[1:]==['--stream'],'stream')
    print(json.dumps(reference(sys.stdin.buffer),sort_keys=True,indent=1))
