"""Rebuild both decision files for every job in Python. No access to the answer key."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
import struct
import time

import numpy as np

from verify import verify, DIMS, MODEL
from chronology import digest, order, packed

ORDER = ('calibrate', 'output', 'small', 'medium', 'large')
D = 2304
N = 16384


def signs():
    out = np.empty(6 * D)
    x = 0x67bd491f
    for i in range(len(out)):
        x ^= (x << 13) & 0xffffffff
        x ^= x >> 17
        x ^= (x << 5) & 0xffffffff
        out[i] = 1 if x & 2**31 else -1
    return out


SIGNS = signs()


def unit(ax):
    n = np.linalg.norm(ax, axis=-1, keepdims=True)
    assert (n > 0).all()
    return ax / n


def vectors(block):
    raw = unit(block.reshape(2,6,D).astype('f8'))
    x = np.zeros((2,N))
    diff = raw.copy()
    diff[:,1:] -= raw[:,:-1]
    x[:, :6*D] = diff.reshape(2,-1) * SIGNS
    # Each base-two axis gets a sum and a difference. Reverse the order here.
    q = x.reshape(2,*([2]*14))
    for axis in range(1,15):
        left, right = np.split(q,2,axis)
        q = np.concatenate((left + right,left - right),axis=axis)
    return raw[:,-1,:], q.reshape(2,N)


def coded(views, kind):
    d = DIMS[kind]
    if not d:
        return np.empty((2,0),dtype='i1')
    a = views[int(kind!='output')][:,:d]
    top = np.abs(a).max(axis=1,keepdims=True)
    return np.floor(0.5 + 127 * a / top).astype('i1')


def header(kind, profile, job, field):
    buf = struct.pack('<4sBBHII',b'IKS1',ORDER.index(kind),field,0,DIMS[kind],0)
    buf += bytes.fromhex(MODEL + job + profile)
    assert len(buf)==112
    return buf


def seal(buf):
    return buf + sha256(buf).digest()


def attach(buf, y, gap, features):
    n = struct.unpack('<H',buf[6:8])[0]
    assert 0 <= n < 16
    return (buf[:6] + struct.pack('<H',n+1) + buf[8:] +
            struct.pack('<If',int(y),gap) + features.tobytes())


def estimate(buf, gap, current):
    n = struct.unpack('<H',buf[6:8])[0]
    prior = np.tanh(gap/3)
    if not n:
        return prior
    z = np.frombuffer(buf,offset=112,dtype=[('y','<u4'),('g','<f4'),('x','i1',(len(current),))])
    assert len(z)==n
    labels = z['y'].astype('f8')*2-1
    pred = np.tanh(z['g'].astype('f8')/3)
    train = np.column_stack((np.ones(n),pred))
    query = np.array([1.,prior])
    if len(current):
        all_x = unit(np.vstack((z['x'],current)).astype('f8'))
        all_x -= all_x[:-1].mean(axis=0)
        all_x /= np.sqrt(max(0.015,np.sum(all_x[:-1]**2)/n))
        train = np.column_stack((train,all_x[:-1]))
        query = np.hstack((query,all_x[-1]))
    # Independent least squares solver, using the minimum-norm solution.
    c = np.linalg.lstsq(train@train.T + 2*np.eye(n), labels-pred, rcond=None)[0]
    return prior + (query@train.T)@c


def replicate(folder, source):
    setup, rows = verify(folder,source)
    data = json.loads(source.read_bytes())
    samples = np.memmap(folder/'samples.f32',dtype='<f4',mode='r').reshape(-1,2,6,D)
    assert np.isfinite(samples).all()
    bank = {k:{} for k in ORDER}
    predictions = {}
    maxdiff = 0.
    total = 0
    t = time.perf_counter()
    for step, (rec,_,feedback) in enumerate(rows):
        job = rec['job']
        labels = feedback['label']
        x = vectors(samples[step])
        gaps = [a['scores'][1]-a['scores'][0] for a in rec['fields']]
        row = dict(base=''.join(a['chosen'] for a in rec['fields']))
        for variant in ORDER:
            ix = bank[variant]
            if job not in ix:
                ix[job] = [header(variant,data['profile'],data['jobs'][job],i) for i in range(2)]
            features = coded(x,variant)
            pair = ix[job]
            ans = [estimate(buf,gap,vec) for buf,gap,vec in zip(pair,gaps,features,strict=True)]
            row[variant] = ''.join('1' if score>0 else '0' for score in ans)
            if rec['proposed']:
                prop = rec['proposed'][variant]
                assert prop['checksums'] == [digest(seal(buf)) for buf in pair]
                delta = max(abs(a-b) for a,b in zip(ans,prop['scores'],strict=True))
                assert delta<1e-9 and row[variant]==prop['prediction'], (variant,step,delta)
                maxdiff = max(maxdiff,delta)
                total+=2
            if labels is not None:
                ix[job] = [attach(buf,y,g,v) for buf,y,g,v in zip(pair,labels,gaps,features,strict=True)]
            if rec['proposed']:
                after = [digest(seal(buf)) for buf in ix[job]]
                assert feedback['results'][variant]['after']==after,(step,variant,job)
        for k,r in row.items():
            predictions.setdefault(k,[]).append(r)
    for variant,cat in bank.items():
        if not total: continue
        for job,pair in cat.items():
            for i,buf in enumerate(pair):
                assert seal(buf)==(folder/'catalog'/f'{job}-{i}-{variant}.bin').read_bytes()
    elapsed = time.perf_counter() - t
    result = dict(arm=setup['mode'], original_calls=len(rows),rechecked_scores=total,
                  max_delta=maxdiff, regenerated_files=(sum(len(c)*2 for c in bank.values()) if total else 0),
                  recovery_seconds=elapsed)
    return result, predictions


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ('folder','source','destination'):
        parser.add_argument(k,type=Path)
    args=parser.parse_args()
    result, predictions = replicate(args.folder,args.source)
    if result['arm']!='smoke':
        predictions={k:{r[2]:v for r,v in zip(order(),p,strict=True)} for k,p in predictions.items()}
    with args.destination.open('xb') as dest:dest.write(packed(predictions))
    print(json.dumps(result,sort_keys=True))
