"""Fit finite trellis coefficients on generated patterns without using a checkpoint."""
from fractions import Fraction
from pathlib import Path
import argparse,time,json
import joint as j
import numpy as np

def generate(seed):
    rng=np.random.default_rng(seed)
    tasks=[]
    for level in (-8,-6,-4,None):
        if level is not None:
            w=rng.normal(0,2.**level,16384).astype('<f2').view('<u2')
        else:
            w=rng.integers(0,1024,16384,dtype='<u2')+9216
        _,where=j.order(w)
        for rate in (31,59):
            buf=rng.bytes((len(where)*rate)//800)
            base=energy('direct',{},w,where,buf)
            assert base>0
            tasks.append((w,where,buf,base))
    return tasks

def energy(arm,conf,w,where,raw):
    y=w.copy()
    j.payload(y,where,arm,conf,len(raw),raw)
    v=(y.view('f2').astype('f8')-w.view('f2').astype('f8'))*2.**24
    e=np.dot(v,v)
    assert e<2**53 and e.is_integer()
    return int(e)

def cost(arm,gen,tasks):
    output=[energy(arm,{arm:gen},w,idx,m) for w,idx,m,_ in tasks]
    score=sum(Fraction(x,b[3]) for x,b in zip(output,tasks,strict=True))/len(tasks)
    return output,score

def draw(rng,g,n):
    valid=[x for x in range(g*n) if x&1 and x>=n]
    return np.array(valid,dtype='u1')[rng.integers(len(valid),size=32)]

def train(arm,tasks,pilot):
    g,n=j.MODES[arm]
    seed=0x1785+13*n+g
    rng=np.random.default_rng(seed)
    t=time.perf_counter()
    history=[]
    record=local=None
    for i in range(96):
        alt=draw(rng,g,n)
        if i%24:
            take=rng.choice(32,4,replace=False)
            x=local[2].copy()
            # Resample equal bytes, preserving the four-position mutation count.
            for c in take:
                while alt[c]==x[c]:alt[c]=draw(rng,g,n)[c]
            x[take]=alt[take]
        else:local=None;x=alt
        details,value=cost(arm,x,tasks)
        history.append(dict(costs=details,score=float(value),gen=x.tobytes().hex()))
        if local is None or value<local[0]:local=(value,i,x)
        if record is None or value<record[0]:record=(value,i,x)
    selected=record[2]
    other,r=cost(arm,selected,pilot)
    for w,where,msg,_ in tasks+pilot:
        y=w.copy()
        j.payload(y,where,arm,{arm:selected},len(msg),msg)
        assert j.payload(y,where,arm,{arm:selected},len(msg))==msg
    return dict(arm=arm,seed=seed,history=history,best=record[1],training=float(record[0]),
        pilot=float(r),test_costs=other,gen=selected.tobytes().hex(),seconds=time.perf_counter()-t)

def main(out):
    fit=generate(184009)
    separately=generate(875424)
    out.mkdir()
    table=dict(standard=[x[-1] for x in fit],other=[x[-1] for x in separately],runs={})
    for arm in j.MODES:
        t=train(arm,fit,separately)
        table['runs'][arm]=t
        print(arm,t['training'],t['pilot'],t['seconds'],flush=True)
    (out/'train.json').write_text(json.dumps(table,indent=2,sort_keys=True,allow_nan=False)+'\n')
    (out/'generators.bin').write_bytes(b''.join(bytes.fromhex(table['runs'][a]['gen']) for a in j.MODES))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',required=True,type=Path)
    main(parser.parse_args().out)
