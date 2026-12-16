"""One causal model pass, a second reading, and its displacement. Use support only."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
import torch as t
from desks import DESKS,key,INPUT
from field_data import SOURCE
from ranges import packed,fit,decode,infer
from echo_report import audit,DEPTHS,VIEWS,RAW


def read(folder,feature,where):
    source=json.loads((folder/'slot-inputs.json').read_bytes())
    assert key(source)==INPUT
    items=[]
    for d,actions in DESKS.items():
        for a in actions.split():
            values=[r for r in source['fit'] if r['action']==a]
            rows=sorted(values,key=lambda r:key(['desks-v1',r['case']]))
            assert len(rows)==8
            items.extend((i//2,d,r) for i,r in enumerate(rows))
    assert len(items)==256
    fit={r['case']:r for _,d,r in items}
    meta=(feature/'features.json').read_bytes()
    assert sha256(meta).hexdigest()==SOURCE
    batches=json.loads(meta)['batches']['fit']['batches']
    steps,z=audit(where.name)
    assert (where/'events.jsonl').read_bytes()==(RAW/(where.name+'.jsonl')).read_bytes()
    for depth in DEPTHS:
        blob=(where/(str(depth)+'.echo')).read_bytes()
        assert sha256(blob).hexdigest()==z['roots'][str(depth)]
        views={k:{} for k in VIEWS}
        for q,r in zip(steps,batches,strict=True):
            count=q['positions']
            assert count==r['positions'] and key([fit[k]['ids'] for k in r['keys']])==r['ids']
            chunk,blob=blob[:count*2304*4],blob[count*2304*4:]
            assert sha256(chunk).hexdigest()==q['digests'][str(depth)]['raw']
            data=t.frombuffer(bytearray(chunk),dtype=t.bfloat16).float().numpy().reshape(2,count,2304)
            assert np.isfinite(data).all()
            for k in r['keys']:
                size=1+len(fit[k]['text'].split())
                assert k not in views['first']
                (a,b),data=data[:,:size],data[:,size:]
                assert np.array_equal(a[0],b[0])
                c=b-a
                c[0]=a[0]
                for v,x in zip(VIEWS,[a,b,c],strict=True):views[v][k]=x
            assert data.shape[1]==0
        assert not blob
        yield depth,items,views


def scores(folder,feature,where):
    for depth,items,views in read(folder,feature,where):
        for name,b in views.items():
            for fold in range(4):
                train=[(d,r) for f,d,r in items if f!=fold]
                test=[(d,r) for f,d,r in items if f==fold]
                x,mu=packed(train,b)
                packet,info=fit(train,x,mu,.5)
                mu,p,names,fields,v=decode(packet,info)
                z,_=packed(test,b,mu)
                got=infer(z,test,p,names,fields,v)
                marks=[]
                for (d,r),a in zip(test,got,strict=True):
                    op=int(r['action']==a[0])
                    right=int(r['args']==a[1])
                    values=int([q for _,q in r['args']]==[q for _,q in a[1]])
                    marks.append([key(r['case']),op,values,right,op*right,key(a)])
                yield dict(depth=depth,view=name,fold=fold,marks=marks,sha=info['sha'],bytes=info['bytes'])


if __name__=='__main__':
    t.set_num_threads(1)
    print(json.dumps(list(scores(*map(Path,sys.argv[1:]))),sort_keys=True,separators=(',',':')))
