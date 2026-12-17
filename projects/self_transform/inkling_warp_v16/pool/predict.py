"""Chronological replay. No private criteria, application rules or answer key."""
from pathlib import Path
import base64
from time import perf_counter_ns
import json
import resource
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chronology import digest, order, packed

INPUT='88d63f801830bf11a8e67406b32fb408a2574ed8d275accddfc1b35aa1171e7a'
NAMES=('private','joint','common','confidence')
D=448


def unit(raw):
    x=np.frombuffer(base64.b64decode(raw,validate=True),dtype='i1').astype('d')
    assert x.shape==(D,) and np.linalg.norm(x)>0
    return x/np.linalg.norm(x)


class Reader:
    def __init__(self):
        self.ids=[]
        self.x=[]
        self.labels=[]
        self.gaps=[]
        self.high_water=0

    def append(self,job,x,gap,label):
        assert self.ids.count(job)<16 and label in [0,1]
        self.ids.append(job)
        self.x.append(x)
        self.gaps.append(float(np.float32(gap)))
        self.labels.append(label*2.-1.)

    def without(self,j):
        temp=Reader()
        for k,x,g,r in zip(self.ids,self.x,self.gaps,self.labels,strict=True):
            if k!=j:
                temp.append(k,x,g,int(r>0))
        return temp

    def ask(self,j,x,g):
        prior=np.tanh(g/3.)
        if not self.ids:
            return np.full(4,prior)
        jobs=np.asarray(self.ids)
        X=np.asarray(self.x)
        z=np.zeros_like(x)
        for k in set(self.ids):
            idx=jobs==k
            center=X[idx].mean(axis=0)
            X[idx]-=center
            scale=max(.015,np.sum(X[idx]**2)/idx.sum())**.5
            X[idx]/=scale
            if j==k:
                z=(x-center)/scale
        p=np.tanh(np.asarray(self.gaps)/3.)
        base=1+np.outer(p,p)
        stamp=1+p*prior
        full=base+X@X.T
        cross=stamp+X@z
        same=jobs[:,None]==jobs
        target=jobs==j
        shared=.5+.5*same
        query=.5+.5*target
        rhs=np.asarray(self.labels)-p
        def run(K,q,labels=rhs):
            K.flat[::len(K)+1]+=2.
            return prior+q@np.linalg.solve(K,labels)
        # Local reader uses only the requested block of its block diagonal system.
        solo=run(full[target][:,target],cross[target],rhs[target]) if target.any() else prior
        joint=run(full*shared,cross*query)
        all_jobs=run(full,cross)
        confidence=run(base*shared,stamp*query)
        self.high_water=max(self.high_water,sum(a.nbytes for a in (
            X,z,p,base,stamp,full,cross,same,target,shared,query,rhs,jobs)))
        return np.array([solo,joint,all_jobs,confidence])


def stream(rows):
    assert len(rows)==480
    banks=[Reader(),Reader()]
    out={}
    timings=[]
    max_error=0.
    for i,((turn,j,key),r) in enumerate(zip(order(),rows,strict=True)):
        t=perf_counter_ns()
        assert i==r['i'] and r['job']==j
        # Both optional outputs must be complete before reading feedback.
        pending=[]
        for c,obs in enumerate(r['fields']):
            x=unit(obs['bytes'])
            gap=obs['gap']
            values=banks[c].ask(j,x,gap)
            assert np.isfinite(values).all()
            assert (values[0]>0)==(obs['local']>0)
            max_error=max(max_error,abs(values[0]-obs['local']))
            assert max_error<=1e-6
            pending.append((x,gap,values))
        assert len(pending)==2
        out[key]=[a[2].tolist() for a in pending]
        if turn<16:
            assert r['label'] in ['00','01','10','11']
            for c,(x,g,values) in enumerate(pending):
                banks[c].append(j,x,g,int(r['label'][c]))
        else:
            assert r['label'] is None
        timings.append(perf_counter_ns()-t)
    assert all(len(b.ids)==320 for b in banks)
    predictions={name:{k:''.join(str(int(v[i]>0)) for v in pair) for k,pair in out.items()}
                 for i,name in enumerate(NAMES)}
    summary=dict(derived=INPUT,predictions=predictions,raw=out,max_error=max_error)
    costs=dict(ns=timings,rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               named_scratch_bytes=max(b.high_water for b in banks),
               parsed_reader_vector_bytes=sum(x.nbytes for b in banks for x in b.x))
    return summary,costs,banks


def read(p):
    source=p.read_bytes()
    assert digest(source)==INPUT
    return json.loads(source)


def save(p,obj):
    with p.open('xb') as fp:
        fp.write(packed(obj))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    src,results,ledger=map(Path,sys.argv[1:])
    scores,charges,_=stream(read(src))
    save(results,scores)
    save(ledger,charges)
    print('all votes recorded',digest(results.read_bytes()),'local residual',scores['max_error'],
          'total active seconds',sum(charges['ns'])/1e9)
