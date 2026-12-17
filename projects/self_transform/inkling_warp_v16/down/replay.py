"""Replay the serialized adapters after the training manifests are externally frozen."""
import argparse
from pathlib import Path
import time
import math

import numpy as np
import torch

from model import SHAPE, RANKS, MODES, fixed, Project, open_file
from chronology import packed, digest, order
from verify import MODES as QUEUES
from verify import FILES, parse
from score import read, score
from paired import compare

now=time.monotonic_ns
REFERENCE='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'


def dist(rows):
    v=sorted(rows)
    return dict(total=sum(v),n=len(v),median=int(np.median(v)),p95=v[math.ceil(.95*len(v))-1],peak=max(v))


def choose(p,factors,i):
    a,b=factors[min(i,len(factors)-1)]
    with torch.no_grad():
        pred=p.scores_for(p.update(a,b))[0]
        assert torch.isfinite(pred).all()
    return pred.tolist()


def run(folder,packet,trained,approval,weights,method,rank):
    report=read(folder/'audit.json')
    queue=read(packet)
    mode=queue['mode']
    assert mode in ('plain','cache') and report['mode']==mode and report['local']['valid']
    assert report['input']==digest(packet.read_bytes())==FILES[QUEUES.index(mode)]
    manifest=trained/'allow.json'
    assert approval==digest(manifest.read_bytes())
    allow=read(manifest)
    assert len(allow)==120
    rows=[e for e in parse(folder/'events.jsonl') if e['event']=='fork']
    assert len(rows)==500
    observations=np.memmap(folder/'samples.f32',dtype='<f4',mode='r',shape=(500,3,SHAPE))
    keys=order()
    total=[]
    load=[]
    prep=[]
    checks=[]
    control=[]
    recover=[]
    receipt={}
    sizes={}
    times=[]
    extra=[]
    overlap=0
    start=now()
    for slot in range(320,500):
        r=rows[slot]
        i=r['i']
        _,job,case=keys[i]
        assert r['job']==job and i==(slot if slot<480 else slot-160)
        x=observations[slot]
        clock=now()
        assert digest(x.tobytes())==r['tag']
        name=f'{job}-{method}-{rank}.bin'
        tag=queue['jobs'][job]
        original=now()
        blob=(trained/name).read_bytes()
        coeff=open_file(blob,allow[name],queue['profile'],tag,method,rank)
        sizes[job]=len(blob)
        entered=now()
        context=[Project(x[k],r['answers'][k]['reply']['scores'],weights) for k in range(3)]
        ready=now()
        first=choose(context[0],coeff,0)
        bit=int(first[1]>first[0])
        second=choose(context[1+bit],coeff,1)
        answer=str(bit)+str(int(second[1]>second[0]))
        done=now()
        old=int(r['voted'][0])
        prev=choose(context[1+old],coeff,1) if old!=bit else second
        fixed=str(bit)+str(int(prev[1]>prev[0]))
        tail=now()
        del coeff,blob
        assert [int(v.original[0,1]>v.original[0,0]) for v in context]==[
            int(s['reply']['chosen']) for s in r['answers']]
        assert digest(x.tobytes())==r['tag']
        finished=now()
        summary=dict(answer=answer,original=r['voted'],forced=fixed,scores=[first,second],forced_scores=prev)
        if slot>=480:
            assert receipt[case]==summary
            extra.append(finished-clock)
        else:
            assert case not in receipt
            receipt[case]=summary
            overlap+=int(bit!=old)
            times.append(finished-clock)
            checks.append(original-clock)
            load.append(entered-original)
            prep.append(ready-entered)
            total.append(done-ready)
            control.append(tail-done)
            recover.append(finished-tail)
    assert len(receipt)==160 and len(sizes)==20
    stop=now()
    return dict(method=method,rank=rank,mode=mode,pin=approval,answers=receipt,first_changed=overlap,
                bytes_by_job=sizes,wall_ns=stop-start,times_ns=dict(overall=dist(times),inspect=dist(checks),
                    read_bind=dist(load),rebuild=dist(prep),eval=dist(total),counterfactual=dist(control),
                    detach_recheck=dist(recover),repeats=dist(extra)))


def grade(results,truth):
    assert digest(truth.read_bytes())==REFERENCE
    y=read(truth)
    masks={}
    for k,result in results.items():
        for field in ('answer','forced','original'):
            key=k if field=='answer' else ('original' if field=='original' else k+'-forced')
            pred={item:('00' if t<16 else result['answers'][item][field]) for t,_,item in order()}
            if key in masks:assert masks[key]==pred
            masks[key]=pred
    stats=score(y,masks)['arms']
    for name,d in results.items():
        d.update(scores=stats[name],forced=stats[name+'-forced'],
                 baseline=stats['original'],comparison=compare(masks['original'],masks[name],y))
    return results


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    parser=argparse.ArgumentParser()
    for param in ('out','packet','fit','head','mixer','truth','save'):parser.add_argument(param,type=Path)
    parser.add_argument('digest')
    a=parser.parse_args()
    tensors=fixed(a.mixer.read_bytes(),a.head.read_bytes())
    results={f'{mode}-{r}':run(a.out,a.packet,a.fit,a.digest,tensors,mode,r) for mode in MODES for r in RANKS}
    grade(results,a.truth)
    with a.save.open('xb') as f:f.write(packed(results))
    for k,d in results.items():
        print(k,d['scores']['joint'],d['forced']['joint'],d['first_changed'],d['comparison']['gained'],
              d['comparison']['lost'],round(d['wall_ns']/1e6,3),'ms hosted replay')
