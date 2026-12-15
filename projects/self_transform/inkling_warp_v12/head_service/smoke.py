"""Smoke test using only the three protected tensors on the original addresses."""
from types import SimpleNamespace
from pathlib import Path
import hashlib,json
from shared import original,fixtures
from mounted import Hybrid,MODES,writer,rs,torch,need
from unittest.mock import patch


def counted(log,label,fn,*args):
    """Observe actual Python SHA inputs in this separate, untimed smoke process only."""
    original=hashlib.sha256
    def observe(data=b'',*other,**options):
        log[label]+=memoryview(data).nbytes
        return original(data,*other,**options)
    log[label]=0
    with patch.object(hashlib,'sha256',observe):
        return fn(*args)


def reference(o):
    # Independent reconstruction from the bytes, with copies confined to this test.
    def d(b):return hashlib.sha256(b).digest()
    if o.side is None:
        block=o.w.reshape(-1)[:65698].tobytes()
        a,b=block[:868],block[868:]
    else:a,b=o.offset.tobytes(),o.side.tobytes()
    need((len(a),len(b))==(868,130528),'index frame')
    return d(d(o.e.tobytes())+d(a)+d(b)).hex()


def smoke():
    m=SimpleNamespace(d=dict.fromkeys(range(819)),layers=[{} for _ in range(24)],conv=None,dist=None,active=[])
    w=writer.holder.read()
    p=Hybrid(m,w,original())
    words=writer.flat(w)
    base=Path(__file__).parent
    raw=(base/'../generation/functions-run/q2.bin').read_bytes()
    x=torch.from_numpy(fixtures()[:8])
    roots={}
    reports={}
    hashes={}
    for tag in ('M','I','F','L'):
        log={}
        counted(log,'registration',p.prepare,tag,raw)
        records=[]
        if tag in MODES:
            evidence=[reference(p.claim)]*2
            for stage,dest in (('enter',0),('install',1)):
                records.append(counted(log,stage,p.step,dest)['digest'])
                evidence.extend([reference(p.claim)]*(2 if dest==0 else 1))
        p.select()
        try:p.step(0)
        except ValueError:pass
        else:raise AssertionError('edit permitted during inference')
        p.calls.clear()
        p.busy=True
        masks=[]
        for i in rs.bp.TRACE:
            t=p.read(x,i,rs.bp.O)
            masks.append(hashlib.sha256(t.numpy()).hexdigest())
        p.verify()
        p.busy=False
        need(p.stats()['calls']==7,'visits')
        p.stop()
        if tag in MODES:
            for stage,dest in (('undo',0),('exit',-1)):
                records.append(counted(log,stage,p.step,dest)['digest'])
                evidence.append(reference(p.claim))
            evidence.append(reference(p.claim))
            need(records[0]==records[2],'idle')
            roots[tag]=records
        reports[tag]=counted(log,'release',p.release)
        need(w is p.words and counted(log,'final',writer.flat,w)==words,'return')
        if tag in MODES:
            frames=reports[tag]['hash_frames']
            need([f[4] for f in frames]==evidence,'digest mismatch')
            hashes[tag]=dict(frames=frames,python=log)
        if tag=='M':first=masks
        elif tag=='I':need(masks==first,'different observations')
    need(reports['I']['external']+reports['I']['offsets']==131396,'wrong index')
    return dict(roots=roots,source=words,hashes=hashes)


if __name__=='__main__':print(json.dumps(smoke(),indent=1,sort_keys=True))
