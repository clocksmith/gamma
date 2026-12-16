"""Fit and evaluate the same outside control on earlier block outputs on the grading host."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
import torch as t
from desks import inputs,DESKS,key
from field_data import states
from ranges import packed,fit,decode,infer
from read_report import audit,DEPTH


def records(old,source,study,depth):
    table=json.loads((source/'features.json').read_bytes())
    batch=[q for s in ('fit','dev') for q in table['batches'][s]['batches']]
    layers,root=audit(study.name)
    raw=(study/(str(depth)+'.states')).read_bytes()
    assert len(raw)==30265344 and sha256(raw).hexdigest()==root[str(depth)]
    by_id={}
    for e,b in zip(layers,batch,strict=True):
        assert e['positions']==b['positions'] and e['nodes']==b['nodes'] and e['digests']['48']==b['sha']
        n=b['positions']*2304*4
        data,raw=raw[:n],raw[n:]
        assert sha256(data).hexdigest()==e['digests'][str(depth)]
        v=np.frombuffer(data,dtype='<f4').reshape(-1,2304)
        assert np.isfinite(v).all()
        for k in b['keys']:
            assert k not in by_id
            z=len(old[k])
            by_id[k],v=v[:z],v[z:]
        assert not len(v)
    assert by_id.keys()==old.keys() and not raw
    return by_id


def main(operation,folder,source,out,study):
    old=states(folder,source)
    tasks=list(inputs(folder))
    train=[(d,r) for d,f,v,q in tasks for r in f+v]
    dev=[(d,r) for d,f,v,q in tasks for r in q]
    assert len(train)==256 and len(dev)==128
    assert operation in ('train','grade')
    training=operation=='train'
    if training:
        out.mkdir()
        book={}
    else:
        book=json.loads((out/'summary.json').read_bytes())
        target={r['case']:r for r in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    grades=[]
    for depth in DEPTH:
        h=records(old,source,study,depth)
        if training:x,mu=packed(train,h)
        for pairing in (0.,.5):
            name=str(depth)+'-'+str(pairing)
            if training:
                packet,report=fit(train,x,mu,pairing)
                (out/report['sha']).write_bytes(packet)
                book[name]=report
                continue
            report=book[name]
            mu,p,labels,classes,link=decode((out/report['sha']).read_bytes(),report)
            assert link==pairing
            z,_=packed(dev,h,mu)
            predictions=infer(z,dev,p,labels,classes,pairing)
            rows=[]
            for (desk,item),(act,args) in zip(dev,predictions,strict=True):
                assert act in DESKS[desk].split() and 1<=len(args)<=4 and all(v in item['text'] for k,v in args)
                q=target[item['case']]
                rows.append([key(item['case']),int(q['action']==act),int(q['args']==args),
                            int([v for _,v in args]==[v for _,v in q['args']]),key([act,args])])
            grades.append(dict(depth=depth,**report,rows=rows))
    if training:(out/'summary.json').write_text(json.dumps(book))
    return book if training else grades


if __name__=='__main__':
    t.set_num_threads(1)
    print(json.dumps(main(sys.argv[1],*map(Path,sys.argv[2:])),sort_keys=True,separators=(',',':')))
