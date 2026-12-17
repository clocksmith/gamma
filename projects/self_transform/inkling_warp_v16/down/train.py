"""Fit six internal adapter controls from observations of the first 16 answers per job."""
from pathlib import Path
import argparse
import platform
import resource
import time

import numpy as np
import torch

from model import SHAPE, MODEL, D, H, MODES, RANKS, Project, fit, fixed, serialize, open_file
from chronology import packed, digest, order, TASKS
from score import read
from verify import FILES
from verify import MODES as QUEUES

now=time.monotonic_ns


def jobs(train):
    work=read(train/'training.json')
    assert work['mode'] in ('plain','cache') and work['bank']==FILES[QUEUES.index(work['mode'])]
    assert work['model']==MODEL and len(work['points'])==320
    assert sorted(work['jobs'])==list(TASKS)
    inputs=np.memmap(train/'train.f32',mode='r',dtype='<f4')
    x=inputs.reshape(320,2,SHAPE)
    scores=np.zeros((320,2,2),dtype='f4')
    labels=np.zeros((320,2),dtype='int64')
    assignment={}
    expected=order()
    for i,row in enumerate(work['points']):
        j=row['job']
        assert j==expected[i][1]
        assert len(row['rows'])==len(row['label'])==2
        for k,v in enumerate(row['rows']):
            assert digest(x[i,k].tobytes())==v['hash']
            labels[i,k]=int(row['label'][k])
            scores[i,k]=v['scores']
        assignment.setdefault(j,[]).append(i)
    assert len(assignment)==20 and all(len(v)==16 for v in assignment.values())
    for j,idx in sorted(assignment.items()):
        yield j,work['profile'],work['jobs'][j],x[idx],scores[idx],labels[idx]


def save(dest,name,raw):
    with (dest/name).open('xb') as f:f.write(raw)
    return digest(raw)


def train_jobs(path,weights,out):
    started=now()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(parents=True,exist_ok=False)
    summary={}
    approvals={}
    # All controls use the same optimizer. Order alternates to expose any startup penalty.
    for j,profile,tag,x,scores,y in jobs(path):
        num=int(j[1:])
        detail={}
        configurations=[(kind,rank) for rank in RANKS for kind in MODES]
        if num%2==0:configurations.reverse()
        for kind,rank in configurations:
            t=now()
            factors=[]
            record=[]
            masks=([slice(None)] if kind=='shared' else [0,1])
            for field,k in enumerate(masks):
                z=Project(x[:,k].reshape(-1,SHAPE),scores[:,k],weights)
                target=torch.from_numpy(y[:,k].reshape(-1))
                r=rank//len(masks)
                seed=1300000+1000*num+10*r+field
                coeff,meta=fit(z,target,r,seed)
                factors.append(coeff)
                record.append(meta)
            trained=now()
            payload=serialize(profile,tag,kind,rank,factors)
            assert len(payload)==144+2*rank*(D+H)
            name=f'{j}-{kind}-{rank}.bin'
            approval=save(out,name,payload)
            approvals[name]=approval
            recovered=open_file((out/name).read_bytes(),approval,profile,tag,kind,rank)
            assert len(recovered)==len(factors)
            assert all(torch.equal(a,b) for v,w in zip(recovered,factors,strict=True) for a,b in zip(v,w,strict=True))
            stop=now()
            detail[name]=dict(bytes=len(payload),fit_ns=trained-t,package_check_ns=stop-trained,
                              total_ns=stop-t,late=stop-t>60_000_000_000,fits=record)
        summary[j]=detail
    assert len(approvals)==120
    manifest=packed(approvals)
    pin=save(out,'allow.json',manifest)
    report=dict(records=summary,labels_sha=digest((path/'training.json').read_bytes()),manifest=pin,
                elapsed_ns=now()-started,torch=str(torch.__version__),numpy=np.__version__,python=platform.python_version(),
                platform=platform.system(),maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(out,'training-report.json',packed(report))
    print(len(approvals),pin,report['elapsed_ns']/1e9,'s',sum(e['late'] for job in summary.values() for e in job.values()),'late')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser()
    for arg in ('path','mixer','head','out'):parser.add_argument(arg,type=Path)
    a=parser.parse_args()
    train_jobs(a.path,fixed(a.mixer.read_bytes(),a.head.read_bytes()),a.out)
