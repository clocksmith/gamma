"""Capture words twice in one causal tree, without predicting the targets."""
from pathlib import Path
import hashlib
import json
import sys
import resource
from time import perf_counter as clock
import torch as t

from mask import sha,check,raw,attach,Resident,emit,runtime
from read_calls import LAYOUT,observe

DEPTHS=(6,48)


def repeat(q):
    user=q.index(200000)+2
    check(q[user-1]==200004 and q[-3:]==[200010,200001,200004],'header')
    return q+q[user:-3],len(q)-user


def tree(item):
    from run import Paths
    both=[repeat(q) for q in item['ids']]
    x=Paths([z[0] for z in both])
    first=[]
    second=[]
    for p,(q,offset),ix,ids in zip(x.ends,both,item['positions'],item['ids'],strict=True):
        path=t.where(x.dist[p]>=0)[0].tolist()
        check([x.ids[i] for i in path]==q and ix==sorted(set(ix)),'ancestry')
        check(max(ix)+offset==len(q)-1 and min(ix)>=len(ids)-offset,'ends')
        check(all(q[i]==q[i+offset] for i in ix),'id')
        # Keep the original decision marker in both views for the action score.
        first.extend([path[len(ids)-1]]+[path[i] for i in ix])
        second.extend([path[len(ids)-1]]+[path[i+offset] for i in ix])
    x.ends=first+second
    return x,len(first)


def run(source,out):
    begin=clock()
    runtime('st15_echo','reading.in open prompt IDs only')
    check(sha(source.read_bytes())==LAYOUT,'inputs')
    resident=Resident(attach())
    emit(event='study',layout=LAYOUT,depths=DEPTHS)
    hashes={d:hashlib.sha256() for d in DEPTHS}
    def resource_check():
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        elapsed=clock()-begin
        check(rss<52*2**20 and elapsed<1800,'cap')
        return dict(peak=rss,seconds=elapsed)
    old={d:(out.parent/'read01'/(str(d)+'.states')).open('rb') for d in DEPTHS if d!=48}
    count=0
    # The first 16 groups are the 256 training requests. Leave dev on disk until a win.
    for j,item in enumerate(json.loads(source.read_bytes())[:16]):
        p,n=tree(item)
        layers=observe(resident.model,p)
        logs={}
        for d,h in hashes.items():
            a,b=layers[d].chunk(2)
            check(a.shape==b.shape==(n,2304) and t.isfinite(layers[d]).all(),'values')
            digest=sha(raw(a))
            # A wider tree changes batch shape. Check possible rounding differences on input.
            expected=sha(old[d].read(n*2304*4)) if d in old else item['checksum']
            data=t.stack((a,b)).to(t.bfloat16).view(t.uint16).contiguous()
            buf=raw(data)
            with (out/(str(d)+'.echo')).open('ab' if j else 'xb') as f:f.write(buf)
            h.update(buf)
            logs[d]=dict(input=digest,original=expected,raw=sha(buf))
        count+=n
        emit(event='step',index=j,nodes=len(p.ids),positions=n,digests=logs,**resource_check())
    for f in old.values():f.close()
    roots={k:x.hexdigest() for k,x in hashes.items()}
    for k,h in roots.items():check(sha((out/(str(k)+'.echo')).read_bytes())==h,'disk')
    resident.verify('echo',full=True)
    emit(event='complete',count=count,roots=roots,**resource_check())


if __name__=='__main__':
    run(*[Path(f).resolve() for f in sys.argv[1:]])
