"""Fit one compact dictionary program per known domain on the worker. No evaluation inputs."""
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter
from hashlib import sha256

import numpy as np
import torch as t
from desks import DESKS
from lex_code import N,D,K,RULES,words,split,make,expand
from ranges import decode,packed
from taps import center,restore

MANIFEST='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
HEAD='b79c4faf549b42e7e9a0f7e8b1777fbd5a3e422b9f9de969db302db7030cd115'
TEACHER='4eb7b46bed666a301e67457e2c49a2ceaddd9415601873058ce8d810ed0c0d1d'
FIT='fa2a8c42699c1004843c1e72e67996934a01fb5487929aa216f3a0112e9965c4'
TASK='f60b72e828765eb5387ce58b9edab72c378d8c8dffbd0507d22774ed13735f71'
SUB=512


def get(f,sha):
    buf=f.read_bytes()
    assert sha256(buf).hexdigest()==sha
    return buf


def vocabulary(path):
    model=json.loads(get(path/'manifest.json',MANIFEST))
    z=model['tensors']['lm_head.weight']
    assert z['shape']==[N,D] and z['dtype']=='BF16'
    vals=bytearray()
    for q in z['spans']:
        with (path/model['shards'][q['shardIndex']]['filename']).open('rb') as f:
            f.seek(q['offset'])
            vals+=f.read(q['size'])
    assert len(vals)==N*D*2 and sha256(vals).hexdigest()==HEAD
    return t.frombuffer(vals,dtype=t.bfloat16).reshape(N,D)


def dictionary(rule,model):
    if rule=='generated':
        # Independent Rademacher rows. Chunk address and generator are part of the protocol.
        gen=t.Generator().manual_seed(162615)
        z=t.empty(N,D)
        for part in z.split(2048):
            part.copy_(t.randint(0,2,part.shape,generator=gen,dtype=t.int32))
        return z.mul_(2).sub_(1).div_(48.)
    y=vocabulary(model).float()
    if rule=='shuffled':
        # A single permutation keeps every row norm and every row-to-row inner product intact.
        y=y[:,t.randperm(D,generator=t.Generator().manual_seed(91027))]
    return y


def matrix(path):
    desk,count=json.loads(get(path/'task',TASK))
    raw=get(path/'fit',FIT)
    assert len(count)==256 and sum(count)==1916 and list(desk)==list(DESKS)
    x=np.frombuffer(raw,dtype='<f4').reshape(-1,D)
    a=0
    h={}
    rows=[]
    for i,n in enumerate(count):
        h[i]=x[a:a+1+n]
        rows.append((None,{'case':i,'text':'w '*n}))
        a+=1+n
    assert a==len(x)
    data=get(path/'detectors',TEACHER)
    mu,p,keys,names,paired=decode(data,dict(sha=TEACHER,link=.5,bytes=len(data)))
    def inputs(u):
        z,_=packed(rows,h,u)
        return z['words'],z['action'].reshape(-1,D)
    return desk,keys,names,mu,p,inputs(mu),inputs(restore(center(mu.numpy())))


def chase(x,y):
    """Orthogonal matching pursuit on one short list. Fit original atom coefficients."""
    b=x.double()
    y=y.double()
    norm=t.linalg.vector_norm(b,dim=1).clamp_min(1e-12)
    a=b/norm[:,None]
    available=(norm>1.e-9)
    basis=t.zeros((K,len(y)),dtype=t.float64)
    residual=y.clone()
    chosen=[]
    for j in range(K):
        score=(a@residual).abs().masked_fill(~available,-1)
        i=int(score.argmax())
        assert available[i]
        v=a[i].clone()
        for _ in range(2):v-=basis[:j].T@(basis[:j]@v)
        mag=t.linalg.vector_norm(v)
        available[i]=False
        if mag<1.e-7:continue
        basis[j]=v/mag
        residual-=basis[j]*t.dot(residual,basis[j])
        chosen.append(i)
    k=len(chosen)
    assert k and k<=K
    sol=t.linalg.lstsq(b[chosen].T,y,driver='gels').solution
    c=np.zeros(K)
    c[:k]=sol.numpy()
    return np.array(chosen+[chosen[0]]*(K-k)),c


def pursuit(bank,z,y):
    """Screen all tokens before fitting each direction on the top 512 by cosine."""
    table=bank@z.T
    length=t.linalg.vector_norm(table,dim=1)
    corr=(table@y).abs()/length[:,None].clamp_min(1.e-12)
    top=corr.topk(SUB,dim=0,largest=True,sorted=True).indices
    columns=[]
    errors=[]
    for i in range(y.shape[1]):
        pool=top[:,i]
        ids,coef=chase(table[pool],y[:,i])
        q=words(pool[ids].numpy(),coef)
        ix,w=split(q)
        u=y[:,i]
        errors.append([float(((table[ix].T@t.from_numpy(w)-u)**2).sum()),float(u.square().sum())])
        columns.append(q)
    return np.stack(columns),np.sum(errors,axis=0).tolist()


def solve(bank,keys,names,p,xy,z):
    roles=p['read'].reshape(D,5,-1).transpose(1,2).reshape(D,-1)
    actions=p['choose'].reshape(2,D,-1).permute(1,2,0).reshape(D,-1)
    r,e=pursuit(bank,z[0],xy[0]@roles)
    a,h=pursuit(bank,z[1],xy[1]@actions)
    prior={('field',k):q for k,q in zip(['']+names,r.reshape(-1,5,K),strict=True)}
    prior.update({('action',k):q for k,q in zip(keys,a.reshape(-1,2,K),strict=True)})
    return prior,e,h


def fields_of(d,local,keys,names,p):
    labels=DESKS[d].split()
    slots=local[d]
    a=[keys.index(k) for k in labels]
    j=[names.index(k) for k in slots]
    m=[0]+[1+i for i in j]
    return labels,slots,dict(length=p['length'][:,m],bias=p['bias'][m],
                             bind=p['bind'][a][:,j],count=p['count'])


def material(blob,bank):
    a,b,mu,p,rule=expand(blob,bank)
    x=b''.join(p[k].numpy().astype('<f4').tobytes() for k in ('choose','read'))
    assert len(x)==D*4*(2*len(a)+5*(len(b)+1))
    return x


def key(x):return sha256(x).hexdigest()


def report(event,**q):
    wall=perf_counter()-START
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert wall<1500 and peak<12*2**20
    print(json.dumps(dict(event=event,seconds=wall,peak=peak,**q),sort_keys=True,allow_nan=False),flush=True)


def run(source,out):
    assert t.get_num_threads()==6 and not t.cuda.is_available()
    local,keys,names,mu,p,xy,z=matrix(source)
    report('source',task=TASK,fit=FIT,program=TEACHER,threads=t.get_num_threads(),
           torch=t.__version__,numpy=np.__version__,manifest=MANIFEST,head=HEAD)
    model=Path(os.environ['MODEL'])
    for rule in RULES:
        bank=dictionary(rule,model)
        assert bank.shape==(N,D) and bank.dtype==t.float32
        digest=key(memoryview(bank.numpy()).cast('B'))
        report('dictionary',rule=rule,sha=digest)
        prior,e,h=solve(bank,keys,names,p,xy,z)
        report('compiled',rule=rule,fields=e,actions=h)
        for d in DESKS:
            packet=make(fields_of(d,local,keys,names,p),mu,prior,rule)
            flat=material(packet,bank)
            dest=out/(rule+'-'+d)
            with dest.with_suffix('.packet').open('xb') as f:f.write(packet)
            with dest.with_suffix('.map').open('xb') as f:f.write(flat)
            report('offer',rule=rule,desk=d,packet=key(packet),size=len(packet),decoded=key(flat),size_map=len(flat))
        del bank,prior
        # A fresh rebuild of the bank must reproduce every expansion.
        bank=dictionary(rule,model)
        assert key(memoryview(bank.numpy()).cast('B'))==digest
        for d in DESKS:
            dest=out/(rule+'-'+d)
            assert material(dest.with_suffix('.packet').read_bytes(),bank)==dest.with_suffix('.map').read_bytes()
        del bank
        report('rebuilt',rule=rule,sha=digest)
    report('complete',size=sum(f.stat().st_size for f in out.glob('*.packet')))


if __name__=='__main__':
    START=perf_counter()
    run(*map(Path,sys.argv[1:]))
