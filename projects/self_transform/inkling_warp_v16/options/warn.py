"""Replay an isolated reliability record per job. This program never accepts later labels."""
from collections import Counter
from hashlib import sha256
from math import exp,isfinite
from pathlib import Path
from struct import pack,unpack
import json,sys
from zipfile import ZipFile
import bounds

ARMS=['direct','selective','plain','retrieve']


def advance(memory,fields,feedback=None):
    n,record=unpack('<Id',memory)
    assert 0<=record<=1
    probability=1
    decision=''
    for f in fields:
        a,b=f['scores']
        assert isfinite(a) and isfinite(b) and a!=b
        v='1' if b>a else '0'
        assert f['chosen']==v
        decision+=v
        probability/=(1+exp(-abs(b-a)))
    assert len(decision)==2
    # These are the only two policies. Decide before inspecting feedback.
    result=dict(answer=decision,local=bool(n and probability>record),fixed=probability>=.90,
                confidence=probability,prior=record,seen=n)
    if feedback is None:return result,memory
    assert feedback in ('00','01','10','11')
    updated=max(record,probability) if decision!=feedback else record
    return result,pack('<Id',n+1,updated)


def replay(items):
    states={}
    outputs=[]
    for row in items:
        identity=row['job']
        mem=states.get(identity,bytes(12))
        first,steady=advance(mem,row['fields'])
        assert steady==mem
        result,updated=advance(mem,row['fields'],row['feedback'])
        assert first==result
        if row['feedback'] is None:assert updated==mem
        states[identity]=updated
        outputs.append(dict(i=row['i'],job=identity,**result))
    return outputs,states


def input_records(path):
    with ZipFile(path) as z:
        prefix='stream/' if 'stream/events.jsonl' in z.namelist() else ''
        raw=z.read(prefix+'events.jsonl')
        assert sha256(raw).hexdigest()+'  events.jsonl' in z.read(prefix+'checks.sha256').decode().splitlines()
    records=[]
    pending=None
    for r in map(json.loads,raw.splitlines()):
        if r.get('repeat'):continue
        if r['event']=='predicted':
            assert pending is None and len(records)==r['i']
            pending=dict(i=r['i'],job=r['job'],fields=r['fields'])
        elif r['event']=='feedback':
            assert pending and pending['i']==r['i']
            assert (r['label'] is None)==(r['i']>=320)
            pending['feedback']=r['label']
            records.append(pending);pending=None
    assert pending is None and len(records)==480
    assert Counter(r['job'] for r in records)==Counter({k:24 for k in set(r['job'] for r in records)})
    assert len(set(r['job'] for r in records))==20
    return records


def forecast(root):
    output={}
    for name in ARMS:
        source=root/bounds.PATHS[name]
        cases=input_records(source)
        baseline,memory=replay(cases)
        assert len(memory)==20 and all(unpack('<Id',s)[0]==16 for s in memory.values())
        assert all(r['seen']==min(16,r['i']//20)for r in baseline)
        # A fresh run with each other job revoked must give the same stream for the survivor.
        for k in memory:
            examples=[r for r in cases if r['job']==k]
            own,cell=replay(examples)
            assert own==[r for r in baseline if r['job']==k] and cell=={k:memory[k]}
            first=own[0]
            assert first['seen']==0 and not first['local'] and not first['prior']
            assert all(x['prior']==own[16]['prior'] for x in own[16:])
        output[name]=dict(inputs=sha256(source.read_bytes()).hexdigest(),
             record_bytes=sum(map(len,memory.values())),rows=baseline)
    return output


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    dest,=map(Path,sys.argv[1:])
    out=forecast(bounds.ROOT)
    with dest.open('x') as f:json.dump(out,f,sort_keys=True,separators=(',',':'),allow_nan=False)
    print('No-key forecasts',sha256(dest.read_bytes()).hexdigest())
