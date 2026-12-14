"""Live single-buffer test on the three actual FP32 matrices. No forward calls and no full copies."""
from pathlib import Path
import os,sys,gc,math,hashlib,resource,time,platform,json
import numpy as np
import torch as t
import group_fit as fit
import group_ops as op
from handoff import receive,need


def make(seed,axis,mode=3):
    raw=hashlib.shake_256(b'GS12'+bytes([seed])).digest(4032)
    steps=[]
    params={}
    for j,k in enumerate(op.SITES):
        z=raw[1344*j:1344*(j+1)]
        mags=bytes(b%40+8 for b in z[288:384])
        f=bytes((b%25-12)%256 if n%5>=3 or op.enable(mode)[n%5] else 0 for n,b in enumerate(z[384:]))
        step=op.Step(k,axis,mode,2,z[:288]+mags,f)
        signs=np.unpackbits(np.frombuffer(z[:288],'u1'),bitorder='little').astype('i1')
        p=np.concatenate(((1-2*signs)*np.repeat(np.frombuffer(mags,'i1'),24),np.frombuffer(f,'i1')))
        params[k]=t.tensor(p,dtype=t.float64)
        need(fit.Spec(k,axis,mode).pack(params[k])==step,'inverse codec')
        steps.append(step)
    return op.encode(steps),params


def order():
    result=[]
    for counts in ('A AB ABC BC C','B BA BCA CA A','C CB CBA BA A','A AC ABC BC B','B BC BAC AC C',
                   'C CA CAB AB A','A AB B','B BA A'):
        result.extend(counts.split()+[''])
    result+=result[:6]
    need(len(result)==50,'step count')
    return result


def domain():
    root=Path(__file__).resolve().parent
    file=root.parent/'response'/'domain.json'
    if not file.exists():file=root/'domain.json'
    ref=json.loads(file.read_bytes())
    arrays=receive(sys.stdin.buffer,ref)
    need(op.anchors(arrays)==ref['sha'],'model revision')
    return arrays


def verify(rt):
    rows=[]
    for axis in (0,1):
        for mode in range(5):
            packet,v=make(0,axis,mode)
            targets={k:fit.Spec(k,axis,mode).expected(t.from_numpy(rt.matrices[k]),v[k]) for k in op.SITES}
            landed=rt.move([packet])
            for k in op.SITES:
                target,n=targets[k]
                actual=hashlib.sha256(memoryview(rt.matrices[k]).cast('B')).hexdigest()
                need(actual==target and landed['counts'][k][2]==n,'word test')
            need(rt.move([])['states']==rt.root,'image restore')
            rows.append(dict(axis=axis,mode=mode,packet=op.sha(packet).hex(),
                          sha=landed['states'],counts=landed['counts'],target=targets))
    return rows


def main():
    need(sys.argv[1:]==['--check-weight-sites'] and t.get_num_threads()==1,'execution')
    rt=op.Runtime(domain(),os.environ['LIFT'])
    a=time.perf_counter()
    proof=verify(rt)
    pre=time.perf_counter()-a
    results=[]
    for part in range(2):
        bank={s:make(i+3*part,part^(i%2))[0] for i,s in enumerate('ABC')}
        def packets(s):return tuple(bank[k] for k in s)
        states={'':rt.root}
        for k in sorted(set(order())-{''}):
            states[k]=rt.move(packets(k))['states']
            need(rt.move([])['states']==rt.root,'direct')
        need(len(set(states.values()))==len(states),'indistinct installs')
        gc.collect()
        rows=[]
        prev=''
        for s in order():
            p=rt.move(packets(s))
            need(p['states']==states[s],'out of order')
            rows.append(dict(before=prev,after=s,**p))
            prev=s
        need(not rt.active and op.anchors(rt.matrices)==rt.root,'final')
        results.append(dict(active_sha=states,records=rows,packets={k:op.sha(x).hex() for k,x in bank.items()}))
    doc=dict(machine=platform.machine(),os=platform.system(),version=platform.release(),
             schedule=results,torch=t.__version__,threads=t.get_num_threads(),peak_raw=resource.getrusage(0).ru_maxrss,
             before=rt.root,final=op.anchors(rt.matrices),proof=proof,verification_s=pre)
    print(json.dumps(doc,sort_keys=True,indent=1,allow_nan=False))


if __name__=='__main__':main()
