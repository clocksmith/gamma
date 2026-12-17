"""Cut a chronological teaching stream and a separate later stream. Both are ungraded."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'runner'))
from prepare import read,ids,digest,save,unique

ROW_PIN='f9150a7c9495373cd4a1af54404dd9bfbe019aecaba8b8af7834157212b650d2'
GRAMMAR=['0','1','00','10','01','11']
WORDS=[150166,155156,150830,149897,149939,158688]
M=2304
N=6
ROW_BYTES=4*N*M
CAP=30.


def table(src):
    assert digest(src.read_bytes())==ROW_PIN
    t=(np.fromfile(src,'<u2').astype('<u4')<<16).view('<f4').reshape(7,M)
    assert np.isfinite(t).all()
    return t


def normalize(x,scale):
    u=np.asarray(x,dtype=np.float32)
    return u/np.sqrt(np.mean(u**2,axis=-1,keepdims=True)+1e-6)*scale


def recover(y,head):
    return CAP*np.tanh((y@head.T)/CAP)


def extract(folder,pack,weights,target):
    cfg=read(pack)
    tokens=cfg['grammar']['tokens']
    assert [tokens[k] for k in GRAMMAR]==WORDS
    h=table(weights)
    index=read(folder/'audit.json')
    assert index['inputs']==digest(pack.read_bytes()) and index['mode']==cfg['mode']
    ledger=[json.loads(v,object_pairs_hook=unique)for v in (folder/'events.jsonl').read_bytes().splitlines()]
    checks=unique([(p,s) for s,p in (q.split('  ')for q in (folder/'checks.sha256').read_text().splitlines())])
    raw=folder/'features.f32'
    assert checks['features.f32']==digest(raw.read_bytes())
    assert checks['events.jsonl']==digest((folder/'events.jsonl').read_bytes())
    v=np.memmap(raw,dtype='<f4',mode='r').reshape(-1,N,M)
    assert np.isfinite(v).all() and v.nbytes==index['samples']
    top=0
    bad=0
    seen=0
    cursor=0
    n=len(cfg['feedback'])
    seq=[]
    start=0
    cut=0
    for r in ledger:
        if r['event']!='advice':continue
        keep=r['kind']=='stream'
        if keep:
            assert r['i']==len(seq)
            q=cfg['cases'][len(seq)]
            assert q['id']==r['id'] and q['job']==r['job']
            seq.append({k:r[k]for k in ['i','job','id','prediction']})
            if len(seq)<=n:seq[-1]['after']=cfg['feedback'][len(seq)-1]
        for view in r['views']:
            assert view['offset']==cursor*ROW_BYTES
            amount=len(view['fields'])
            group=v[cursor:cursor+amount]
            assert digest(group.tobytes())==view['feature']
            for f,x in zip(view['fields'],group,strict=True):
                choices=GRAMMAR[:2]if len(f['scores'])==2 else GRAMMAR[2:]
                y=normalize(x[-1],h[0])
                s=recover(y,h[1:3]if len(choices)==2 else h[3:])
                delta=float(np.max(np.abs(np.array(f['scores'])-s)))
                bad+=int(choices[int(s.argmax())]!=f['chosen'])
                top=max(top,delta)
                seen+=1
            cursor+=amount
        if keep:
            start=cursor
            if len(seq)==n:cut=cursor
    assert len(seq)==len(cfg['cases']) and cursor==len(v)
    if not cfg['toy']:assert [q['id']for q in seq]==ids()
    report=dict(votes=seen,delta=top,mismatches=bad,input=index['inputs'],rows=ROW_PIN,
                mode=cfg['mode'],raw=checks['features.f32'],events=checks['events.jsonl'])
    stride=2 if cfg['mode']in ['alone','together']else 1
    assert cut==n*stride and start==len(seq)*stride
    assert 0<=top<0.0002 and not bad,(top,bad)
    target.mkdir()
    for side,rows,features in [('before',seq[:n],v[:cut]),('after',seq[n:],v[cut:start])]:
        d=target/side
        d.mkdir()
        assert all(('after'in x)==(side=='before')for x in rows)
        data=features.tobytes()
        report[side]=dict(trace=digest(data),queue=save(d/'queue.json',rows))
        with (d/'observations.raw').open('xb') as f:f.write(data)
    return report


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    target=Path(sys.argv[4])
    info=extract(*map(Path,sys.argv[1:]))
    print(info['mode'],info['votes'],info['delta'],info['mismatches'],save(target/'parity.json',info))
