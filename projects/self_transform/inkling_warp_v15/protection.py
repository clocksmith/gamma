"""Compile an exact compatibility graph on finite FP32 traces and replay on Inkling."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import networkx
import numpy as np
import torch as t
from compatible import candidates, cut, edges, exhaustive, rank
from mask import HERE, check, sha, emit, runtime, attach, Resident, rows
from common import raw
from live import groups, PROBES, BASE
from mediation import routing, TRACE

BIAS='mlp.gate.e_score_correction_bias'


class Capture:
    def __init__(self):
        self.route=[]
        self.activation=[]

    def select(self,i,scores,ids,w):
        check(i==TRACE[len(self.route)%48],'visit')
        self.route.append(ids.numpy().astype('uint8'))
        self.activation.append(scores.numpy())
        return ids

    def mix(self,i,weight):
        return weight

    def by_layer(self,seq):
        check(len(seq)>0 and len(seq)%48==0,'incomplete')
        return [np.vstack([x for j,x in enumerate(seq) if TRACE[j%48]==i]) for i in range(24)]

    def usage(self):
        return np.array([np.bincount(q.flatten(),minlength=128) for q in self.by_layer(self.route)])

    def fingerprint(self):
        return sha(b''.join(v.tobytes() for v in self.route))


def collect(session,batches=None):
    capture=Capture()
    with routing(session,capture):
        z=session.probe() if batches is None else t.cat([session.serve.full(b,[]) for b in batches])
    check(t.isfinite(z).all(),'logits')
    return capture,sha(raw(z)),z.argmax(1).tolist()


def greedy(pairs,v,order):
    keep=np.zeros(len(v),dtype=bool)
    for q in order:
        if v[q] and not any(keep[j] for j in pairs[q]):
            keep[q]=True
    return keep


def build(weights,protected,demand):
    program=[]
    rows=[]
    begin=perf_counter()
    for l,(tensor,x,y,n) in enumerate(zip(weights,protected.by_layer(protected.activation),
            protected.by_layer(protected.route),demand,strict=True)):
        b=tensor.numpy()
        check(np.array_equal(rank(x,b,8),y),'exact source parity')
        gap=int(n.sum())-128*n
        direction=np.where(gap>=0,1,-1)
        table,z,steps=candidates(x,b,8,direction)
        es=edges(table,z,direction)
        v=np.where(steps>0,1+np.abs(gap),0)
        chosen,flow=cut(es,v,direction)
        check(np.array_equal(rank(x,np.where(chosen,z,b),8),y),'optimal route')
        conflicts=[set() for _ in range(128)]
        for i,j in es:
            conflicts[i].add(j)
            conflicts[j].add(i)
        g=greedy(conflicts,v,sorted(range(128),key=lambda i:(-int(v[i]),i)))
        h=greedy(conflicts,v,sorted(range(128),key=lambda i:(-v[i]/(len(conflicts[i])+1),i)))
        bestside=(direction>0) if sum(v[direction>0])>=sum(v[direction<0]) else (direction<0)
        bestside &= v>0
        for other in (g,h,bestside):
            check(int(v@other)<=int(v@chosen),'better control')
            check(np.array_equal(rank(x,np.where(other,z,b),8),y),'infeasible control')
        proposal=z.view('uint32')^b.view('uint32')
        check(((proposal!=0)==(steps>0)).all(),'support')
        program.append(proposal)
        rows.append(dict(layer=l,points=len(x),scores=sha(x.tobytes()),
            sign=direction.tolist(),steps=steps.tolist(),values=v.tolist(),conflicts=es,
            chosen=chosen.astype(int).tolist(),dual=flow,
            greedy=g.astype(int).tolist(),degree=h.astype(int).tolist(),
            side=bestside.astype(int).tolist(),potential=int(v.sum()),retained=int(v@chosen)))
    emit(event='compile',seconds=perf_counter()-begin,networkx=networkx.__version__,numpy=np.__version__)
    return np.stack(program),rows


def digest(weights):
    h=sha256()
    for w in weights:
        h.update(raw(w))
    return h.hexdigest()


def encode(xor,mask,root):
    # Self-contained, no original bias values or training labels.
    payload=b'RB01'+bytes.fromhex(root)+xor.astype('<u4').tobytes()+np.packbits(mask).tobytes()
    return payload+sha256(payload).digest()


@contextmanager
def apply(weights,packet):
    start=perf_counter()
    check(len(packet)==12740 and packet[:4]==b'RB01' and
          sha(packet[:-32])==packet[-32:].hex(),'program')
    root=packet[4:36].hex()
    check(digest(weights)==root,'stale')
    bits=np.frombuffer(packet,dtype='<u4',count=3072,offset=36)
    active=np.unpackbits(np.frombuffer(packet,dtype='uint8',count=384,offset=36+12288))
    delta=t.from_numpy((bits*active).view('int32').reshape(24,128))
    for w,x in zip(weights,delta,strict=True):
        alt=t.bitwise_xor(w.view(t.int32),x).view(t.float32)
        check(t.isfinite(alt).all(),'nonfinite')
    completed=0
    info={}
    try:
        for w,x in zip(weights,delta,strict=True):
            w.view(t.int32).bitwise_xor_(x)
            completed+=1
        info['install_ms']=1000*(perf_counter()-start)
        yield info
    finally:
        start=perf_counter()
        for i in reversed(range(completed)):
            weights[i].view(t.int32).bitwise_xor_(delta[i])
        check(digest(weights)==root,'restore')
        info['undo_ms']=1000*(perf_counter()-start)


def effect(ref,other):
    a,b=[np.concatenate(q.route) for q in (ref,other)]
    sets=(np.sort(a,axis=1)!=np.sort(b,axis=1)).any(1)
    return dict(positions=len(a),changed=int((a!=b).any(1).sum()),membership=int(sets.sum()),
                digest=other.fingerprint())


def imbalance(trace):
    n=trace.usage()
    return float((n.max(axis=1)/n.mean(axis=1)).mean())


def main(out):
    runtime('st15_bias','retain_16,train_prompts,dev_prompts')
    tok=attach()
    emit(event='brute',counts=exhaustive())
    inputs={}
    for label in ('train','dev'):
        data=rows(tok,label)
        inputs[label]=[list(b.values()) for b in groups(data)]
    if '--check' in sys.argv:
        return
    session=Resident(tok)
    weights=[w[BIAS] for w in session.model.layers]
    check(len(weights)==24 and all(w.dtype==t.float32 and tuple(w.shape)==(128,)
        and w.is_contiguous() and w is session.model.d[f'model.layers.{i}.'+BIAS]
        for i,w in enumerate(weights)),'router binding')
    root=digest(weights)
    protected,z,_=collect(session)
    check(z==PROBES and sha(raw(session.ref))==z,'logit parity')
    demand=collect(session,inputs['train'])[0].usage()
    emit(event='input',model=BASE,bias=root,logits=z,route=protected.fingerprint(),
         decisions=sum(map(len,protected.route)))
    program,decisions=build(weights,protected,demand)
    proof=out/'packing.json'
    with proof.open('x') as f:
        json.dump(decisions,f,sort_keys=True,separators=(',',':'))
        f.write('\n')
    keep=np.array([r['chosen'] for r in decisions],dtype=bool)
    count=sum(len(r['conflicts']) for r in decisions)
    emit(event='graph',eligible=int((program!=0).sum()),pairs=count,chosen=int(keep.sum()),
         edges_sha=sha(proof.read_bytes()),proof_bytes=proof.stat().st_size,
         objectives={k:sum(int(np.dot(r[k],r['values'])) for r in decisions)
                     for k in ('side','greedy','degree','chosen')})
    dev,z0,top0=collect(session,inputs['dev'])
    emit(event='outside',sha=z0,route=dev.fingerprint(),imbalance=imbalance(dev))
    # Predictions are evaluated only after the graph and all choices are frozen.
    for arm,mask in [('chosen',keep),('all',program!=0)]:
        packet_bytes=encode(program,mask,root)
        p=out/(arm+'.rb')
        with p.open('xb') as f:
            f.write(packet_bytes)
        with apply(weights,p.read_bytes()) as timing:
            cap,active,_=collect(session)
            e=effect(protected,cap)
            check((e['changed']==0)==(arm=='chosen' or count==0),'certificate')
            if arm=='chosen':
                check(active==PROBES,'protected behavior')
                u,z1,top1=collect(session,inputs['dev'])
                emit(event='transfer',arm=arm,sha=z1,imbalance=imbalance(u),
                     first_changes=sum(a!=b for a,b in zip(top0,top1,strict=True)),**effect(dev,u))
            emit(event='active',arm=arm,packet=sha(packet_bytes),bytes=len(packet_bytes),
                 sha=active,bias=digest(weights),**e)
        emit(event='closed',arm=arm,**timing)
        session.verify(arm,full=True)
    emit(event='complete',count=2)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
